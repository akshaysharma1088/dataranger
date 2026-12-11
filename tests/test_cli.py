import pytest

from dataranger import __version__
from dataranger.cli import main


def test_version_string():
    assert __version__.count(".") == 2


def test_plan_lists_six_stages(capsys):
    assert main(["plan"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert len(out) == 6 and out[3].startswith("4. Verify")


def test_patrol_reads_schema_qualified_tables(tmp_path):
    import duckdb
    from datetime import date, timedelta

    from dataranger.bench import generate, inject

    case = inject(generate(7, "small", start=date.today() - timedelta(days=60)))
    db = str(tmp_path / "shop.duckdb")
    con = duckdb.connect(db)
    con.execute("create schema gold")
    for name, df in [("transactions", case.warehouse["transactions"]),
                     ("customers", case.warehouse["customers"]),
                     ("manifest", case.manifest)]:
        con.register(f"src_{name}", df)
        con.execute(f"create table gold.{name} as select * from src_{name}")
    con.close()

    out = tmp_path / "report"
    rc = main(["patrol", "--db", db, "--table", "gold.transactions", "--ref-table", "gold.customers",
               "--manifest-table", "gold.manifest", "--out", str(out)])
    assert rc == 0
    assert (out / "dashboard.html").exists()

    con = duckdb.connect(db)
    con.execute("create table transactions as select * from gold.transactions")
    con.execute("create table customers as select * from gold.customers")
    con.execute("create table manifest as select * from gold.manifest")
    con.close()

    from dataranger.patrol import from_duckdb
    facts, refs, man = from_duckdb(db, "transactions", "customers", "manifest")
    assert len(facts) == len(case.warehouse["transactions"])



def _patrol_files(tmp_path, planted):
    """Write a two-day warehouse whose control totals match, or are wrong on day 2."""
    import pandas as pd

    tx = pd.DataFrame({
        "txn_id": [1, 2, 3, 4],
        "txn_date": pd.to_datetime(["2026-03-01", "2026-03-01", "2026-03-02", "2026-03-02"]),
        "customer_id": [1, 2, 1, 2], "channel": ["web"] * 4, "category": ["a"] * 4,
        "amount": [10.0, 20.0, 10.0, 20.0],
    })
    man = pd.DataFrame({
        "txn_date": pd.to_datetime(["2026-03-01", "2026-03-02"]), "channel": ["*", "*"],
        "n": [2, 2], "amount": [30.0, 60.0 if planted else 30.0],
    })
    facts, refs, manifest = tmp_path / "t.csv", tmp_path / "r.csv", tmp_path / "m.csv"
    tx.to_csv(facts, index=False)
    pd.DataFrame({"customer_id": [1, 2]}).to_csv(refs, index=False)
    man.to_csv(manifest, index=False)
    return ["--facts-file", str(facts), "--ref-file", str(refs), "--manifest-file", str(manifest),
            "--out", str(tmp_path / "report"), "--lateness-days", "100000"]


def test_patrol_quiet_keeps_stdout_empty_when_nothing_needs_review(tmp_path, capsys):
    # A nightly job wants an empty log when there is nothing to do.
    assert main(["patrol", *_patrol_files(tmp_path, planted=False), "--quiet"]) == 0
    assert capsys.readouterr().out == ""


def test_patrol_quiet_still_prints_the_summary_when_an_incident_escalates(tmp_path, capsys):
    assert main(["patrol", *_patrol_files(tmp_path, planted=True), "--quiet"]) == 0
    out = capsys.readouterr().out
    assert "incidents:" in out and "for you" in out


def test_patrol_quiet_with_json_is_refused(tmp_path, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["patrol", *_patrol_files(tmp_path, planted=False), "--quiet", "--json"])
    assert exc.value.code == 2
    assert "--quiet" in capsys.readouterr().err


@pytest.mark.parametrize("open_report", [False, True])
def test_demo_opens_dashboard_only_when_requested(tmp_path, monkeypatch, open_report):
    import webbrowser

    monkeypatch.chdir(tmp_path)
    out = tmp_path / "report with spaces"
    dashboard = out / "dashboard.html"
    opened = []

    def open_browser(url):
        assert dashboard.is_file()
        opened.append(url)
        return True

    monkeypatch.setattr(webbrowser, "open", open_browser)
    args = ["demo", "--out", out.name]
    if open_report:
        args.append("--open")
    assert main(args) == 0
    assert dashboard.is_file()
    assert opened == ([dashboard.as_uri()] if open_report else [])


@pytest.mark.parametrize("failure", ["false", "browser-error", "os-error"])
def test_demo_open_failure_is_nonfatal(tmp_path, monkeypatch, capsys, failure):
    import webbrowser

    out = tmp_path / "report"
    dashboard = out / "dashboard.html"

    def open_browser(url):
        assert dashboard.is_file()
        assert url == dashboard.as_uri()
        if failure == "browser-error":
            raise webbrowser.Error("No browser")
        if failure == "os-error":
            raise OSError("No browser")
        return False

    monkeypatch.setattr(webbrowser, "open", open_browser)
    assert main(["demo", "--out", str(out), "--open"]) == 0
    assert dashboard.is_file()
    assert str(dashboard) in capsys.readouterr().err


def test_patrol_reads_jsonl_and_ndjson_identically_to_csv(tmp_path, capsys):
    import json
    import pandas as pd
    from dataranger.patrol import from_files

    facts_rows = [
        {"txn_id": 1, "txn_date": "2026-03-01", "customer_id": 1, "channel": "web", "category": "a", "amount": 10.0},
        {"txn_id": 2, "txn_date": "2026-03-01", "customer_id": 2, "channel": "web", "category": "a", "amount": 20.0},
        {"txn_id": 3, "txn_date": "2026-03-02", "customer_id": 1, "channel": "web", "category": "a", "amount": 10.0},
        {"txn_id": 4, "txn_date": "2026-03-02", "customer_id": 2, "channel": "web", "category": "a", "amount": 20.0},
    ]
    refs_rows = [{"customer_id": 1}, {"customer_id": 2}]
    man_rows = [
        {"txn_date": "2026-03-01", "channel": "*", "n": 2, "amount": 30.0},
        {"txn_date": "2026-03-02", "channel": "*", "n": 2, "amount": 60.0},
    ]

    def write_jsonl(path, rows):
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    # CSV baseline
    csv_out = tmp_path / "csv_report"
    (tmp_path / "csv_in").mkdir(exist_ok=True)
    csv_args = _patrol_files(tmp_path / "csv_in", planted=True)
    csv_args[csv_args.index("--out") + 1] = str(csv_out)
    assert main(["patrol", *csv_args, "--json"]) == 0
    csv_summary = json.loads(capsys.readouterr().out)

    # JSONL + NDJSON
    jdir = tmp_path / "json_in"
    jdir.mkdir()
    facts_jl = jdir / "facts.jsonl"
    refs_nd = jdir / "refs.ndjson"
    man_jl = jdir / "totals.jsonl"
    write_jsonl(facts_jl, facts_rows)
    write_jsonl(refs_nd, refs_rows)
    write_jsonl(man_jl, man_rows)

    facts_df, refs_df, man_df = from_files(str(facts_jl), str(refs_nd), str(man_jl))
    assert pd.api.types.is_numeric_dtype(facts_df["amount"])
    assert pd.api.types.is_datetime64_any_dtype(facts_df["txn_date"]) or str(facts_df["txn_date"].iloc[0]) == "2026-03-01"
    assert len(refs_df) == 2 and len(man_df) == 2

    jsonl_out = tmp_path / "jsonl_report"
    assert main([
        "patrol",
        "--facts-file", str(facts_jl),
        "--ref-file", str(refs_nd),
        "--manifest-file", str(man_jl),
        "--out", str(jsonl_out),
        "--lateness-days", "100000",
        "--json",
    ]) == 0
    jsonl_summary = json.loads(capsys.readouterr().out)
    assert jsonl_summary["incidents"] == csv_summary["incidents"]
    assert jsonl_summary["incidents"] == 1


def test_unsupported_file_extension_lists_jsonl_and_ndjson(tmp_path):
    from dataranger.patrol import from_files
    from dataranger.totals import build

    bad = tmp_path / "facts.xml"
    bad.write_text("<rows/>", encoding="utf-8")
    with pytest.raises(ValueError, match=r"\.jsonl.*\.ndjson"):
        from_files(str(bad), str(bad), str(bad))
    with pytest.raises(ValueError, match=r"\.jsonl.*\.ndjson"):
        build(facts_file=str(bad))


def test_totals_reads_jsonl_facts_file(tmp_path):
    import json
    from dataranger.totals import build

    rows = [
        {"txn_date": "2026-03-01", "channel": "web", "amount": 12.5},
        {"txn_date": "2026-03-01", "channel": "app", "amount": 7.5},
    ]
    jl = tmp_path / "facts.jsonl"
    jl.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    totals = build(facts_file=str(jl))
    whole_day = totals[totals["channel"] == "*"].iloc[0]
    assert whole_day["n"] == 2
    assert whole_day["amount"] == pytest.approx(20.0)
