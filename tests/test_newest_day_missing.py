"""The newest day never loaded: its control totals are there, so the patrol must not call the table clean."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from datetime import date, timedelta

import pandas as pd
import pytest

from dataranger import patrol as patrol_module
from dataranger.cli import main
from dataranger.patrol import Mapping, patrol

DAYS = [date(2026, 10, 1) + timedelta(days=i) for i in range(28)]
NEWEST = DAYS[-1]  # Wednesday 2026-10-28
COLUMNS = ["txn_id", "customer_id", "txn_date", "channel", "amount"]
ROWS = [("card", 10.0), ("card", 20.0), ("card", 30.0), ("card", 40.0), ("web", 5.0), ("web", 15.0)]
REFS = pd.DataFrame({"customer_id": range(1, 7)})


def _facts(*missing):
    return pd.DataFrame([[i * 100 + j, j + 1, d, channel, amount] for i, d in enumerate(DAYS) if d not in missing
                         for j, (channel, amount) in enumerate(ROWS)], columns=COLUMNS)


def _totals(days=DAYS):
    """What the source says of each day, by hand: six rows and 120.00, of which card 100.00 and web 20.00."""
    return pd.DataFrame([[d, segment, n, amount] for d in days
                         for segment, n, amount in (("*", 6, 120.0), ("card", 4, 100.0), ("web", 2, 20.0))],
                        columns=["txn_date", "channel", "n", "amount"])


def _decisions(facts, totals, today, **options):
    res = patrol(facts, REFS, totals, Mapping(category=None), today=today, **options)
    return {r["partition"]: r["decision"] for r in res.incidents}


def _after(days):
    return NEWEST + timedelta(days=days)


def _cli(tmp_path, *flags):
    """From files, as a user runs it: totals from the source, then a patrol of the table without its newest day."""
    paths = {name: str(tmp_path / f"{name}.csv") for name in ("source", "facts", "refs", "totals")}
    _facts().to_csv(paths["source"], index=False)
    _facts(NEWEST).to_csv(paths["facts"], index=False)
    REFS.to_csv(paths["refs"], index=False)
    assert main(["totals", "--facts-file", paths["source"], "--out", paths["totals"]]) == 0
    out = tmp_path / "out"
    code = main(["patrol", "--facts-file", paths["facts"], "--ref-file", paths["refs"], "--manifest-file",
                 paths["totals"], "--out", str(out), "--summary-md", str(tmp_path / "summary.md"),
                 "--junit-out", str(tmp_path / "junit.xml"), "--fail-on-escalate", *flags])
    return (code, pd.read_csv(out / "incidents.csv"), (tmp_path / "summary.md").read_text(encoding="utf-8"),
            ET.parse(tmp_path / "junit.xml").getroot())


def test_a_newest_day_that_never_loaded_goes_to_a_person_in_every_output(tmp_path, capsys):
    code, incidents, summary, junit = _cli(tmp_path, "--quiet")
    assert code == 2
    assert "1 for you" in capsys.readouterr().out
    assert incidents[["partition", "problems", "decision"]].to_numpy().tolist() == [
        [NEWEST.isoformat(), "missing_partition", "escalate"]]
    assert "Nothing needs a person" not in summary
    assert f"| {NEWEST.isoformat()} | missing_partition |" in summary
    assert "across 28 days and 162 rows" in summary
    assert (junit.get("tests"), junit.get("failures"), junit.get("skipped")) == ("1", "1", "0")
    record = json.loads((tmp_path / "out" / "audit.jsonl").read_text(encoding="utf-8"))
    assert (record["context"]["rows"], record["context"]["source_rows"]) == (0, 6)
    assert '"missing_partition"' in (tmp_path / "out" / "dashboard.html").read_text(encoding="utf-8")
    assert len(pd.read_csv(tmp_path / "out" / "fixed_version.csv")) == 162  # nothing is invented for the day


def test_inside_the_lateness_window_it_is_still_open_in_every_output(tmp_path, capsys):
    code, incidents, summary, junit = _cli(tmp_path, "--json", "--lateness-days", "100000")
    assert code == 0
    printed = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert (printed["incidents"], printed["escalate"], printed["still_open"]) == (1, 0, 1)
    assert incidents[["partition", "problems", "decision"]].to_numpy().tolist() == [
        [NEWEST.isoformat(), "late_open", "still open"]]
    assert "1 still waiting on late data" in summary
    assert (junit.get("tests"), junit.get("failures"), junit.get("skipped")) == ("1", "0", "1")
    context = json.loads((tmp_path / "out" / "audit.jsonl").read_text(encoding="utf-8"))["context"]
    assert (context["rows"], context["source_rows"], context["gap"]) == (0, 6, 1.0)


@pytest.mark.parametrize("today, code", [(NEWEST, 0), (_after(1), 2)])
def test_without_a_given_date_the_clock_of_the_machine_decides(tmp_path, monkeypatch, today, code):
    class Clock(date):
        @classmethod
        def today(cls):
            return today

    monkeypatch.setattr(patrol_module, "date", Clock)
    assert _cli(tmp_path)[0] == code


@pytest.mark.parametrize("days_later, lateness_days, decision", [
    (1, 0, "escalate"), (1, 1, "still open"), (2, 1, "escalate"), (2, 2, "still open"), (3, 2, "escalate")])
def test_its_window_counts_back_from_yesterday(days_later, lateness_days, decision):
    assert _decisions(_facts(NEWEST), _totals(), _after(days_later), lateness_days=lateness_days) == {
        NEWEST.isoformat(): decision}


def test_each_unloaded_day_leaves_the_window_on_its_own():
    assert _decisions(_facts(*DAYS[-3:]), _totals(), _after(1), lateness_days=2) == {
        "2026-10-26": "escalate", "2026-10-27": "still open", "2026-10-28": "still open"}


def test_the_window_of_a_loaded_day_does_not_move():
    short = _facts(NEWEST).iloc[-30:-1]  # five loaded days, too few to know a usual volume; 2026-10-27 lacks a row
    assert _decisions(short, _totals(), _after(2), lateness_days=1) == {
        "2026-10-27": "still open", "2026-10-28": "escalate"}


def test_a_missing_day_between_loaded_days_is_reported_as_before():
    assert _decisions(_facts(DAYS[-2]), _totals(), _after(1), lateness_days=5) == {"2026-10-27": "escalate"}


def _changed(column, value):
    totals = _totals().astype({column: object})
    totals.loc[totals["txn_date"] == NEWEST, column] = value
    return totals


QUIET = {
    "the day is not over": (_totals(), NEWEST),
    "the totals run ahead into the future": (_totals([*DAYS, *(_after(i) for i in range(1, 60))]), NEWEST),
    "a closed day with 0 rows": (_changed("n", 0), _after(5)),
    "a blank row count": (_changed("n", None), _after(5)),
    "a blank date": (_changed("txn_date", None), _after(5)),
    "the totals do not mention the day": (_totals(DAYS[:-1]), _after(5)),
    "no total for the whole day": (_totals().query("channel != '*' or txn_date != @NEWEST"), _after(5)),
}


@pytest.mark.parametrize("case", QUIET)
def test_no_alarm_for(case):
    totals, today = QUIET[case]
    res = patrol(_facts(NEWEST), REFS, totals, Mapping(category=None), today=today)
    assert res.incidents == []
    assert res.days[-1] == "2026-10-27"


def test_days_the_totals_leave_out_are_not_reported():
    weekend = [date(2026, 10, 24), date(2026, 10, 25)]
    facts = _facts(*weekend, *DAYS[-3:])  # loaded up to Friday 2026-10-23
    totals = _totals([d for d in DAYS if d not in weekend])
    assert _decisions(facts, totals, _after(1)) == {d.isoformat(): "escalate" for d in DAYS[-3:]}


def test_without_any_totals_only_the_loaded_days_are_reported():
    assert _decisions(_facts(NEWEST), _totals([]), _after(5)) == {d.isoformat(): "escalate" for d in DAYS[:-1]}


def test_source_rows_reload_the_day():
    res = patrol(_facts(NEWEST), REFS, _totals(), Mapping(category=None), source_facts=_facts(), today=_after(1))
    assert [(r["partition"], r["decision"], r["applied"]) for r in res.incidents] == [
        (NEWEST.isoformat(), "auto-fixed", "reload()")]
    assert res.fixed_table[COLUMNS].to_numpy().tolist() == _facts().to_numpy().tolist()


@pytest.mark.parametrize("missing", [DAYS[10:], DAYS[10:-1]], ids=["newest day missing", "newest day loaded"])
def test_source_retention_counts_back_from_the_newest_day_of_the_patrol(missing):
    """A long stall must not make old days reloadable: how far back the source reaches does not depend on it."""
    got = _decisions(_facts(*missing), _totals(), _after(1), source_facts=_facts(), retention_days=2)
    assert got == {d.isoformat(): "auto-fixed" if d >= date(2026, 10, 26) else "escalate" for d in missing}
