"""Restrictions from a playbook (#125): a team's rule can send a proven fix to a person, never the reverse."""
import json
from datetime import date
from pathlib import Path

import pytest

from dataranger import restrictions as rs
from dataranger.bench import generate, inject
from dataranger.cli import main
from dataranger.patrol import Mapping, patrol, write_outputs

START = date(2026, 9, 1)  # fixed, so the planted problems do not move with the calendar
SAMPLE = Path(__file__).resolve().parent.parent / "examples" / "runbooks" / "playbook.yml"


@pytest.fixture(scope="module")
def case():
    return inject(generate(7, "small", start=START))


def run(case, specs=None, table="gold.payments"):
    rules = rs.parse({"restrictions": specs}) if specs is not None else None
    return patrol(case.warehouse["transactions"], case.warehouse["customers"], case.manifest, Mapping(),
                  restrictions=rules, table=table)


def decisions(res):
    return {r.get("partition"): r["decision"] for r in res.incidents}


@pytest.mark.parametrize("specs", [
    [{"never_autofix": "always"}],
    [{"never_autofix": "always", "when": "duplicate_keys"}],
    [{"never_autofix": "month_end", "last_days": 28}],
    [{"never_autofix": "quarter_end", "last_days": 15}],
    [{"never_autofix": ["2026-09-18", "2026-09-28"]}],
    [{"escalate_if_rows_changed_over": 0}],
    [{"escalate_if_amount_changed_over": 0}],
    [{"escalate_if_rows_changed_over": 10}, {"never_autofix": "always", "when": ["scale_shift", "null_spike"]}],
])
def test_a_restriction_can_only_turn_an_automatic_fix_into_an_escalation(case, specs):
    before, after = decisions(run(case)), decisions(run(case, specs))
    assert before.keys() == after.keys()
    for partition, was in before.items():
        now = after[partition]
        assert now == was or (was == "auto-fixed" and now == "escalate"), (partition, was, now)


def test_a_held_fix_is_left_out_of_the_fixed_table_and_names_its_rule(case):
    plain = run(case)
    held = run(case, [{"never_autofix": ["2026-09-18"], "reason": "audit in progress"}])
    r = next(r for r in held.incidents if r["partition"] == "2026-09-18")
    assert r["decision"] == "escalate" and "applied" not in r
    assert r["restricted_by"] == {"restriction": 1, "rule": "never fix automatically on 2026-09-18: audit in progress"}
    assert r["chosen"]["residual"] <= held.lam  # the fix was proven; the rule, not the gate, held it
    day = lambda res: res.fixed_table[res.fixed_table["txn_date"].astype(str) == "2026-09-18"]
    original = case.warehouse["transactions"]
    assert len(day(held)) == (original["txn_date"].astype(str) == "2026-09-18").sum()  # untouched
    assert len(day(plain)) < len(day(held))  # without the rule the duplicates are removed
    others = lambda res: {p: d for p, d in decisions(res).items() if p != "2026-09-18"}
    assert others(held) == others(plain)


def test_without_restrictions_nothing_changes(case):
    assert decisions(run(case, [])) == decisions(run(case))
    assert all("restricted_by" not in r for r in run(case, []).incidents)


def test_a_restriction_for_another_table_does_not_apply(case):
    assert decisions(run(case, [{"never_autofix": "always", "table": "orders"}])) == decisions(run(case))
    held = run(case, [{"never_autofix": "always", "table": "payments"}])  # the short name matches gold.payments
    assert "auto-fixed" not in decisions(held).values()
    assert decisions(run(case, [{"never_autofix": "always", "table": "silver.payments"}])) == decisions(run(case))


def test_size_limits_look_at_what_the_fix_would_change(case):
    plain = decisions(run(case))
    fixed_days = {p for p, d in plain.items() if d == "auto-fixed"}
    assert decisions(run(case, [{"escalate_if_rows_changed_over": 10**9}])) == plain
    assert decisions(run(case, [{"escalate_if_amount_changed_over": 10**12}])) == plain
    none_left = decisions(run(case, [{"escalate_if_rows_changed_over": 0}]))
    assert all(none_left[p] == "escalate" for p in fixed_days)


def applies(spec, day, **kw):
    facts = dict(table="gold.payments", detectors=["duplicate_keys"], rows_changed=5, amount_changed=-120.0) | kw
    return rs.parse({"restrictions": [spec]})[0].applies(day=day, **facts)


def test_the_calendar_rules():
    assert applies({"never_autofix": "month_end"}, date(2026, 11, 30))
    assert not applies({"never_autofix": "month_end"}, date(2026, 11, 29))
    assert applies({"never_autofix": "month_end", "last_days": 2}, date(2026, 11, 29))
    assert applies({"never_autofix": "month_end"}, date(2028, 2, 29)) and not applies({"never_autofix": "month_end"}, date(2028, 2, 28))
    assert applies({"never_autofix": "quarter_end"}, date(2026, 12, 31))
    assert not applies({"never_autofix": "quarter_end"}, date(2026, 11, 30))
    assert applies({"never_autofix": "quarter_end", "last_days": 3}, date(2026, 9, 28))
    assert applies({"never_autofix": ["2026-12-25"]}, date(2026, 12, 25)) and not applies({"never_autofix": ["2026-12-25"]}, date(2026, 12, 26))
    assert applies({"never_autofix": "2026-12-25"}, date(2026, 12, 25))
    assert not applies({"never_autofix": "always", "when": "scale_shift"}, date(2026, 6, 1))
    assert applies({"escalate_if_amount_changed_over": 100}, date(2026, 6, 1))  # a fall of 120 counts as 120
    assert not applies({"escalate_if_rows_changed_over": 5}, date(2026, 6, 1))


@pytest.mark.parametrize("data, message", [
    ([], "expected a mapping"),
    ({"fixes": []}, "unknown key 'fixes'"),
    ({"restrictions": {}}, "must be a list"),
    ({"restrictions": ["month_end"]}, "restriction 1: expected a mapping"),
    ({"restrictions": [{"never_autofix": "month_end"}, {"never_auto_fix": "always"}]}, "restriction 2: unknown key 'never_auto_fix'"),
    ({"restrictions": [{"table": "payments"}]}, "give exactly one of"),
    ({"restrictions": [{"never_autofix": "always", "escalate_if_rows_changed_over": 1}]}, "give exactly one of"),
    ({"restrictions": [{"never_autofix": "weekends"}]}, "never_autofix takes"),
    ({"restrictions": [{"never_autofix": ["31-12-2026"]}]}, "is not a date"),
    ({"restrictions": [{"escalate_if_rows_changed_over": "many"}]}, "expected a number"),
    ({"restrictions": [{"escalate_if_amount_changed_over": -1}]}, "expected a number"),
    ({"restrictions": [{"never_autofix": "always", "when": "duplicates"}]}, "unknown problem 'duplicates'"),
    ({"restrictions": [{"never_autofix": "always", "last_days": 2}]}, "last_days is a whole number"),
    ({"restrictions": [{"never_autofix": "month_end", "last_days": 0}]}, "last_days is a whole number"),
])
def test_a_wrong_playbook_says_which_entry_and_why(data, message):
    with pytest.raises(ValueError, match=message):
        rs.parse(data)


def test_the_sample_playbook_loads_and_reads_well():
    pytest.importorskip("yaml")
    rules = rs.load(SAMPLE)
    assert [r.describe() for r in rules] == [
        "never fix automatically on the last 2 days of the month (table payments): month-end close, the finance controller signs off",
        "never fix automatically when scale_shift fired: confirm the factor with the channel owner first",
        "ask a person when a fix changes the amount by more than 1,000,000",
    ]


def test_loading_a_playbook_file(tmp_path):
    good = tmp_path / "rules.json"
    good.write_text(json.dumps({"restrictions": [{"never_autofix": "always"}]}), encoding="utf-8")
    assert len(rs.load(good)) == 1
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError, match="could not read bad.json"):
        rs.load(tmp_path / "bad.json")
    (tmp_path / "rules.txt").write_text("restrictions: []", encoding="utf-8")
    with pytest.raises(ValueError, match="must be .yml, .yaml or .json"):
        rs.load(tmp_path / "rules.txt")
    with pytest.raises(ValueError, match="is not a file"):
        rs.load(tmp_path / "missing.yml")


def _files(case, tmp_path):
    for name, frame in (("f", case.warehouse["transactions"]), ("r", case.warehouse["customers"]), ("t", case.manifest)):
        frame.to_csv(tmp_path / f"{name}.csv", index=False)
    return ["--facts-file", str(tmp_path / "f.csv"), "--ref-file", str(tmp_path / "r.csv"),
            "--manifest-file", str(tmp_path / "t.csv"), "--table", "gold.payments"]


def test_the_patrol_command_takes_a_playbook(case, tmp_path, capsys):
    book = tmp_path / "playbook.json"
    book.write_text(json.dumps({"restrictions": [{"never_autofix": "always", "when": "scale_shift",
                                                   "reason": "confirm the factor first"}]}), encoding="utf-8")
    assert main(["patrol", *_files(case, tmp_path), "--out", str(tmp_path / "out"), "--playbook", str(book), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["held_by_playbook"] == [{"partition": "2026-09-16",
                                            "rule": "never fix automatically when scale_shift fired: confirm the factor first"}]
    page = (tmp_path / "out" / "dashboard.html").read_text(encoding="utf-8")
    assert "Your playbook holds it for a person" in page and "confirm the factor first" in page
    audit = [json.loads(line) for line in (tmp_path / "out" / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["partition"] for r in audit if r.get("restricted_by")] == ["2026-09-16"]

    assert main(["patrol", *_files(case, tmp_path), "--out", str(tmp_path / "out2"), "--playbook", str(book)]) == 0
    assert "1 proven fix was held for a person by your playbook." in capsys.readouterr().out


def test_a_wrong_playbook_stops_the_patrol_before_it_reads_anything(case, tmp_path):
    book = tmp_path / "playbook.json"
    book.write_text(json.dumps({"restrictions": [{"never_autofix": "sometimes"}]}), encoding="utf-8")
    with pytest.raises(SystemExit, match="restriction 1: never_autofix takes"):
        main(["patrol", *_files(case, tmp_path), "--out", str(tmp_path / "out"), "--playbook", str(book)])


def test_the_mcp_patrol_tools_take_a_playbook(case, tmp_path):
    from dataranger.mcp_server import patrol_files

    _files(case, tmp_path)
    book = tmp_path / "playbook.json"
    book.write_text(json.dumps({"restrictions": [{"never_autofix": "always"}]}), encoding="utf-8")
    args = dict(facts_file=str(tmp_path / "f.csv"), ref_file=str(tmp_path / "r.csv"),
                manifest_file=str(tmp_path / "t.csv"), category="category")
    plain = patrol_files(**args, out_dir=str(tmp_path / "a"))
    held = patrol_files(**args, out_dir=str(tmp_path / "b"), playbook=str(book))
    assert plain["auto_fixed"] > 0 and held["auto_fixed"] == 0
    assert held["escalate"] == plain["escalate"] + plain["auto_fixed"]
    assert sum("held_by_playbook" in i for i in held["needs_a_person"]) == plain["auto_fixed"]
    with pytest.raises(ValueError, match="is not a file"):
        patrol_files(**args, out_dir=str(tmp_path / "c"), playbook=str(tmp_path / "missing.yml"))


def test_the_markdown_summary_names_what_was_held(case, tmp_path):
    from dataranger.summary import markdown

    res = run(case, [{"never_autofix": ["2026-09-18"]}])
    write_outputs(res, tmp_path, table="gold.payments")
    assert "1 proven fix was held for a person by the playbook: 2026-09-18 (never fix automatically on 2026-09-18)." in markdown(res, "gold.payments")
