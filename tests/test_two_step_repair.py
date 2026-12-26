"""A day with two faults must be written with both repairs, not only proven with both."""

from __future__ import annotations

import json
from datetime import date, timedelta

import pandas as pd
import pytest

from dataranger import patrol as patrol_module
from dataranger.cli import main
from dataranger.patrol import Mapping, patrol

DAYS = [date(2026, 10, 1) + timedelta(days=i) for i in range(40)]
BAD = DAYS[25]
COLUMNS = ["txn_id", "customer_id", "txn_date", "channel", "amount"]
CARD, WEB = [10.0, 20.0, 30.0, 40.0], [5.0, 15.0]  # every true day: card 100.00, web 20.00
IDS = [2501, 2502, 2503, 2504, 2505, 2506]  # the bad day: four card rows, then two web rows
RESENT = 9001  # a new key for a row that was sent again


def _day(d, first_id, card="card"):
    amounts = [(card, a) for a in CARD] + [("web", a) for a in WEB]
    return [[first_id + i, i + 1, d, channel, amount] for i, (channel, amount) in enumerate(amounts)]


def _run(tmp_path, bad_rows, card="card"):
    """Patrol 39 clean days and one bad day from files. Returns the bad day's record and the written table."""
    source = [row for i, d in enumerate(DAYS) for row in _day(d, i * 100 + 1, card)]
    loaded = [row for row in source if row[2] != BAD] + bad_rows
    paths = {name: str(tmp_path / f"{name}.csv") for name in ("source", "facts", "refs", "totals")}
    pd.DataFrame(source, columns=COLUMNS).to_csv(paths["source"], index=False)
    pd.DataFrame(loaded, columns=COLUMNS).to_csv(paths["facts"], index=False)
    pd.DataFrame({"customer_id": range(1, 7)}).to_csv(paths["refs"], index=False)
    assert main(["totals", "--facts-file", paths["source"], "--out", paths["totals"]]) == 0
    out = tmp_path / "out"
    assert main(["patrol", "--facts-file", paths["facts"], "--ref-file", paths["refs"], "--manifest-file",
                 paths["totals"], "--out", str(out), "--quiet", "--fail-on-escalate"]) == 0
    records = [json.loads(line) for line in (out / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r["partition"] for r in records] == [BAD.isoformat()]
    written = pd.read_csv(out / "fixed_version.csv").sort_values("txn_id")
    return records[0], written[COLUMNS].to_numpy().tolist()


def _true_table(card="card"):
    return [[k, c, d.isoformat(), channel, a] for i, day in enumerate(DAYS)
            for k, c, d, channel, a in _day(day, i * 100 + 1, card)]


def _card_in_cents(rows, card="card"):
    return [[k, c, d, ch, a * 100 if ch == card else a] for k, c, d, ch, a in rows]


def _rows():
    return _day(BAD, IDS[0])


def _copy(row, **changes):
    return [changes.get(name, value) for name, value in zip(COLUMNS, row)]


# Every pair of automatic repairs a patrol can put together, with the rows that call for it.
PAIRS = {
    "dedupe_business() then rescale(channel=card, factor=0.01)":
        lambda r: _card_in_cents([*r, _copy(r[0], txn_id=RESENT)]),
    "dedupe_business() then rescale(factor=0.01)":
        lambda r: [_copy(x, amount=x[4] * 100) for x in [*r, _copy(r[0], txn_id=RESENT)]],
    "dedupe(key=txn_id) then rescale(channel=card, factor=0.01)":
        lambda r: _card_in_cents([*r, _copy(r[0])]),
    "dedupe(keep=last, key=txn_id) then rescale(channel=card, factor=0.01)":
        lambda r: _card_in_cents([_copy(r[0], amount=99.0), *r]),
    "dedupe(key=txn_id) then dedupe_business()":
        lambda r: [*r, _copy(r[0], amount=99.0), _copy(r[1], txn_id=RESENT)],
    "dedupe(keep=last, key=txn_id) then dedupe_business()":
        lambda r: [_copy(r[0], amount=99.0), *r, _copy(r[1], txn_id=RESENT)],
}


@pytest.mark.parametrize("fix", PAIRS)
def test_both_repairs_reach_the_written_table(tmp_path, fix):
    record, written = _run(tmp_path, PAIRS[fix](_rows()))
    assert (record["decision"], record["applied"]) == ("auto-fixed", fix)
    assert written == _true_table()


def test_card_amounts_by_hand(tmp_path):
    """True 100.00. Loaded in cents with the first payment sent again: 11,000.00."""
    loaded = PAIRS["dedupe_business() then rescale(channel=card, factor=0.01)"](_rows())
    assert sum(r[4] for r in loaded if r[3] == "card") == 11_000.0
    _, written = _run(tmp_path, loaded)
    assert [r[4] for r in written if r[2] == BAD.isoformat() and r[3] == "card"] == [10.0, 20.0, 30.0, 40.0]


def test_a_segment_name_with_a_comma_is_rescaled(tmp_path):
    name = "Retail, online"
    record, written = _run(tmp_path, _card_in_cents(_day(BAD, IDS[0], name), name), card=name)
    assert (record["decision"], record["applied"]) == ("auto-fixed", f"rescale(channel={name}, factor=0.01)")
    assert written == _true_table(name)


@pytest.mark.parametrize("fix, rows", [
    ("rescale(channel=card, factor=0.01)", lambda r: _card_in_cents(r)),
    ("dedupe_business()", lambda r: [*r, _copy(r[0], txn_id=RESENT)]),
    ("dedupe(key=txn_id)", lambda r: [*r, _copy(r[0])]),
])
def test_one_repair_is_written_as_before(tmp_path, fix, rows):
    record, written = _run(tmp_path, rows(_rows()))
    assert (record["decision"], record["applied"]) == ("auto-fixed", fix)
    assert written == _true_table()


def test_a_repaired_day_that_misses_its_totals_goes_to_a_person(monkeypatch):
    """The last check before writing: if applying the proven fix gives another result, nothing is written."""
    source = pd.DataFrame([row for i, d in enumerate(DAYS) for row in _day(d, i * 100 + 1)], columns=COLUMNS)
    by_day = source.groupby("txn_date").agg(n=("amount", "size"), amount=("amount", "sum")).reset_index()
    facts = pd.concat([source, source[source["txn_id"] == IDS[0]]], ignore_index=True)

    class Broken:
        @staticmethod
        def apply(fix, part, source_part, customers):
            return part.iloc[2:]  # one row too few

    monkeypatch.setattr(patrol_module, "F", Broken)
    result = patrol(facts, pd.DataFrame({"customer_id": range(1, 7)}), by_day.assign(channel="*"),
                    Mapping(category=None))
    (record,) = result.incidents
    assert record["chosen"]["fix"] == "dedupe(key=txn_id)"
    assert record["decision"] == "escalate" and "applied" not in record
    assert record["held_for"]
    assert len(result.fixed_table) == len(facts)  # the day stays as it was loaded
