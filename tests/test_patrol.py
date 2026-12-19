import json
from datetime import date

import duckdb
import pandas as pd
import pytest

from dataranger.bench import generate, inject
from dataranger.cli import main
from dataranger.patrol import Mapping, patrol, write_outputs


def test_patrol_with_renamed_columns_never_touches_input(tmp_path):
    case = inject(generate(5, "small", n_days=40))
    facts = case.warehouse["transactions"].rename(columns={"txn_id": "id", "amount": "amt", "channel": "src"})
    before = facts.copy()
    man = case.manifest.rename(columns={"channel": "src"})
    res = patrol(facts, case.warehouse["customers"], man.rename(columns={"txn_date": "txn_date"}),
                 Mapping(key="id", amount="amt", segment="src"))
    pd.testing.assert_frame_equal(facts, before)
    assert {"id", "amt", "src"} <= set(res.fixed_table.columns)
    write_outputs(res, tmp_path)
    page = (tmp_path / "dashboard.html").read_text()
    data = json.loads(page.split('<script type="application/json" id="data">')[1].split("</script>")[0])
    assert len(data["incidents"]) == len(res.incidents)
    assert '"correct"' not in page and '"kinds"' not in page
    for line in open(tmp_path / "audit.jsonl"):
        assert '"correct"' not in line and '"kinds"' not in line


def test_cli_demo_and_patrol(tmp_path, capsys):
    assert main(["demo", "--out", str(tmp_path / "demo")]) == 0
    assert "fixed" in capsys.readouterr().out
    case = inject(generate(6, "small", n_days=40))
    db = str(tmp_path / "w.duckdb")
    con = duckdb.connect(db)
    con.register("t", case.warehouse["transactions"])
    con.execute("create table facts as select * from t")
    con.register("c", case.warehouse["customers"])
    con.execute("create table customers as select * from c")
    con.register("m", case.manifest)
    con.execute("create table manifest as select * from m")
    con.close()
    assert main(["patrol", "--db", db, "--table", "facts", "--ref-table", "customers", "--manifest-table", "manifest",
                 "--category", "category", "--out", str(tmp_path / "rep")]) == 0
    assert "fixed" in capsys.readouterr().out
    audit = [json.loads(line) for line in open(tmp_path / "rep" / "audit.jsonl")]
    labels = pd.DataFrame({"partition": [a["partition"] for a in audit if not a["table_level"]], "verdict": "right"})
    labels.to_csv(tmp_path / "labels.csv", index=False)
    assert main(["calibrate", "--audit", str(tmp_path / "rep" / "audit.jsonl"), "--labels", str(tmp_path / "labels.csv")]) == 0
    assert "not enough" in capsys.readouterr().out  # a handful of incidents cannot certify 1%


def test_cli_patrol_reads_csv_files(tmp_path, capsys):
    case = inject(generate(7, "small", n_days=40))
    case.warehouse["transactions"].to_csv(tmp_path / "facts.csv", index=False)
    case.warehouse["customers"].to_csv(tmp_path / "customers.csv", index=False)
    case.manifest.to_csv(tmp_path / "manifest.csv", index=False)
    out = tmp_path / "rep"
    assert main(["patrol", "--facts-file", str(tmp_path / "facts.csv"), "--ref-file", str(tmp_path / "customers.csv"),
                 "--manifest-file", str(tmp_path / "manifest.csv"), "--category", "category",
                 "--out", str(out)]) == 0
    assert (out / "dashboard.html").exists()
    # --table is optional on the file path: the report title falls back to the facts file name.
    assert "DataRanger patrol: facts" in (out / "dashboard.html").read_text()
    assert "incidents" in capsys.readouterr().out


def test_cli_patrol_rejects_mixed_or_partial_sources(tmp_path):
    csv = str(tmp_path / "facts.csv")
    pd.DataFrame({"a": [1]}).to_csv(csv, index=False)
    mixed = ["patrol", "--facts-file", csv, "--ref-file", csv, "--manifest-file", csv,
             "--db", "w.duckdb", "--table", "facts", "--ref-table", "customers", "--manifest-table", "manifest"]
    with pytest.raises(SystemExit):
        main(mixed)
    with pytest.raises(SystemExit):
        main(["patrol"])  # neither source given
    with pytest.raises(SystemExit):
        main(["patrol", "--facts-file", csv])  # file source but incomplete


def test_patrol_rejects_missing_key_column():
    case = inject(generate(5, "small", n_days=40))
    facts = case.warehouse["transactions"]
    man = case.manifest
    with pytest.raises(SystemExit, match=r"facts table has no column 'wrong_id' \(--key\)"):
        patrol(facts, case.warehouse["customers"], man, Mapping(key="wrong_id"))


def test_patrol_rejects_missing_ref_key():
    case = inject(generate(5, "small", n_days=40))
    facts = case.warehouse["transactions"]
    man = case.manifest
    with pytest.raises(SystemExit, match=r"reference table has no column 'missing_cust' \(--ref-key\)"):
        patrol(facts, case.warehouse["customers"], man, Mapping(ref_key="missing_cust"))


def test_cli_patrol_wrong_key_exits_clearly(tmp_path, capsys):
    case = inject(generate(8, "small", n_days=40))
    db = str(tmp_path / "w.duckdb")
    con = duckdb.connect(db)
    con.register("t", case.warehouse["transactions"])
    con.execute("create table transactions as select * from t")
    con.register("c", case.warehouse["customers"])
    con.execute("create table customers as select * from c")
    con.register("m", case.manifest)
    con.execute("create table control_totals as select * from m")
    con.close()
    with pytest.raises(SystemExit) as ei:
        main(["patrol", "--db", db, "--table", "transactions", "--ref-table", "customers",
              "--manifest-table", "control_totals", "--key", "wrong_id", "--out", str(tmp_path / "o")])
    # SystemExit from our raise carries the message; argparse uses code too
    msg = str(ei.value)
    if msg in ("0", "1", "2"):
        msg = capsys.readouterr().err or capsys.readouterr().out
    assert "wrong_id" in msg and "--key" in msg


def test_patrol_single_valued_category_no_runtime_warning():
    import warnings
    from dataranger.bench.detect import detect

    case = inject(generate(42, "small", n_days=40))
    facts = case.warehouse["transactions"].copy()
    facts["category"] = "default"
    man = case.manifest
    with warnings.catch_warnings():
        warnings.simplefilter("error", RuntimeWarning)
        res = patrol(facts, case.warehouse["customers"], man, Mapping())
        assert res is not None
        findings = detect({**case.warehouse, "transactions": facts}, sorted(man["txn_date"].unique()))
        assert isinstance(findings, list)


def test_segment_labels_are_text_on_both_sides():
    """The control totals write the segment as text, so the facts have to be compared as text too.

    `totals` casts the segment to varchar to put '*' on the whole-day row, and an integer `channel`
    in the facts then matched nothing: the patrol crashed in the context builder, sorting a set of
    mixed strings and integers.
    """
    facts = pd.DataFrame({"txn_id": ["a", "b"], "customer_id": ["c1", "c2"],
                          "txn_date": ["2026-12-18", "2026-12-18"], "channel": [1, 2],
                          "category": ["a", "a"], "amount": [10.0, 5.0]})
    man = pd.DataFrame({"txn_date": [date(2026, 12, 18)], "channel": ["*"], "n": [2], "amount": [15.0]})
    mp = Mapping()
    assert mp.to_internal(facts)["channel"].tolist() == ["1", "2"]
    assert mp.totals_to_internal(man)["channel"].tolist() == ["*"]


def test_a_missing_segment_stays_missing():
    """Rows with no segment count toward the whole day only, so the label must not become 'nan'."""
    facts = pd.DataFrame({"txn_id": ["a"], "customer_id": ["c1"], "txn_date": ["2026-12-18"],
                          "channel": [None], "category": ["a"], "amount": [10.0]})
    assert pd.isna(Mapping().to_internal(facts)["channel"].tolist()[0])


def test_cli_patrol_accepts_totals_built_from_a_facts_file_with_a_numeric_segment(tmp_path):
    """The documented flow: build control totals from your own file, then patrol against them."""
    rows = ["txn_id,customer_id,txn_date,channel,amount"]
    for day in ("2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"):
        rows += [f"t1-{day},c1,{day},1,10.00", f"t2-{day},c2,{day},1,20.00", f"t3-{day},c2,{day},2,5.00"]
    facts = tmp_path / "facts.csv"
    facts.write_text("\n".join(rows) + "\n")
    refs = tmp_path / "refs.csv"
    refs.write_text("customer_id,name\nc1,Ann\nc2,Bob\n")
    totals = tmp_path / "totals.csv"
    assert main(["totals", "--facts-file", str(facts), "--out", str(totals)]) == 0

    out = tmp_path / "report"
    assert main(["patrol", "--facts-file", str(facts), "--ref-file", str(refs),
                 "--manifest-file", str(totals), "--out", str(out)]) == 0
    page = (out / "dashboard.html").read_text()
    data = json.loads(page.split('<script type="application/json" id="data">')[1].split("</script>")[0])
    channels = {c for inc in data["incidents"] for c in (inc.get("channels") or {})}
    assert channels <= {"1", "2"}, channels


def test_a_segment_that_arrives_as_a_float_matches_totals_written_as_integers():
    """A numeric `channel` with a blank in the column is read as a float, so the facts say 1.0.

    The control totals never see that: DuckDB reads the same column as BIGINT (an empty field is
    NULL), so they say 1. A whole number has to read the same on both sides; a fraction keeps it.
    """
    facts = pd.DataFrame({"txn_id": ["a", "b"], "customer_id": ["c1", "c2"],
                          "txn_date": ["2026-12-18", "2026-12-18"], "channel": [1.0, 2.5],
                          "category": ["a", "a"], "amount": [10.0, 5.0]})
    man = pd.DataFrame({"txn_date": [date(2026, 12, 18), date(2026, 12, 18)],
                        "channel": ["1", "2.5"], "n": [1, 1], "amount": [10.0, 5.0]})
    mp = Mapping()
    assert mp.to_internal(facts)["channel"].tolist() == ["1", "2.5"]
    assert mp.totals_to_internal(man)["channel"].tolist() == ["1", "2.5"]


def test_a_totals_file_that_says_1_0_matches_integer_facts():
    """The mirror case: totals written from a float column say 1.0 where the facts say 1."""
    facts = pd.DataFrame({"txn_id": ["a"], "customer_id": ["c1"], "txn_date": ["2026-12-18"],
                          "channel": [1], "category": ["a"], "amount": [10.0]})
    man = pd.DataFrame({"txn_date": [date(2026, 12, 18)], "channel": ["1.0"], "n": [1], "amount": [10.0]})
    mp = Mapping()
    assert mp.to_internal(facts)["channel"].tolist() == ["1"]
    assert mp.totals_to_internal(man)["channel"].tolist() == ["1"]


def test_a_fractional_segment_keeps_its_fraction():
    facts = pd.DataFrame({"txn_id": ["a"], "customer_id": ["c1"], "txn_date": ["2026-12-18"],
                          "channel": [1.5], "category": ["a"], "amount": [10.0]})
    assert Mapping().to_internal(facts)["channel"].tolist() == ["1.5"]


def test_cli_patrol_reports_no_gap_when_a_numeric_segment_column_has_a_blank(tmp_path):
    """The reproduction from the issue: totals built from the same rows, then a patrol that agrees."""
    rows = ["txn_id,customer_id,txn_date,channel,amount"]
    for day in ("2026-12-15", "2026-12-16", "2026-12-17"):
        rows += [f"t1-{day},c1,{day},1,10.00", f"t2-{day},c2,{day},1,20.00", f"t3-{day},c2,{day},2,5.00"]
    rows += ["t1-2026-12-18,c1,2026-12-18,1,10.00", "t2-2026-12-18,c2,2026-12-18,1,20.00",
             "t3-2026-12-18,c2,2026-12-18,2,5.00", "t4-2026-12-18,c1,2026-12-18,,7.00"]
    facts = tmp_path / "facts.csv"
    facts.write_text("\n".join(rows) + "\n")
    refs = tmp_path / "refs.csv"
    refs.write_text("customer_id,name\nc1,Ann\nc2,Bob\n")

    db = str(tmp_path / "w.duckdb")
    con = duckdb.connect(db)
    con.execute(f"create table facts as select * from read_csv_auto('{facts}')")
    con.close()
    totals = tmp_path / "totals.csv"
    assert main(["totals", "--db", db, "--table", "facts", "--out", str(totals)]) == 0

    out = tmp_path / "report"
    assert main(["patrol", "--facts-file", str(facts), "--ref-file", str(refs),
                 "--manifest-file", str(totals), "--out", str(out)]) == 0
    assert (out / "incidents.csv").read_text().strip().splitlines() == [
        "partition,problems,decision,action,tier,residual"]
