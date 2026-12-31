"""A key column that holds a number in one row and the same number as text in another.

SQLite and spreadsheets allow it. Such a column used to stop the patrol with a Python error when it came from
SQLite, because 224 and '224' cannot be put in order together. They are now compared as text, as they already
were for a CSV file or a workbook."""
import csv
import sqlite3

import pandas as pd

from dataranger.cli import main
from dataranger.patrol import Mapping, _mixes_text, _same_key_type, patrol
from dataranger.repair.verify import hash_total

DAY = "2026-10-12"


def _orders() -> pd.DataFrame:
    rows, order_id = [], 1
    for day in pd.date_range("2026-10-01", periods=20).strftime("%Y-%m-%d"):
        for i in range(20):
            rows.append({"order_id": order_id, "customer_id": order_id % 10 + 1, "order_date": day,
                         "channel": "store" if i % 2 == 0 else "web", "amount": float(10 + i)})
            order_id += 1
    return pd.DataFrame(rows)


def _totals(orders: pd.DataFrame) -> pd.DataFrame:
    out = []
    for day, part in orders.groupby("order_date"):
        out.append({"order_date": day, "channel": "*", "n": len(part), "amount": part["amount"].sum(),
                    "hash_total": hash_total(part, "order_id", "amount")})
        for channel, rows in part.groupby("channel"):
            out.append({"order_date": day, "channel": channel, "n": len(rows), "amount": rows["amount"].sum(),
                        "hash_total": None})
    return pd.DataFrame(out)


def _warehouse(tmp_path, again):
    """A SQLite file where one order of DAY was loaded a second time, with `again(order_id)` as its key."""
    orders = _orders()
    repeated = orders[orders["order_date"] == DAY].iloc[3]
    db = tmp_path / "warehouse.db"
    con = sqlite3.connect(db)
    try:
        con.execute("create table orders (order_id, customer_id, order_date text, channel text, amount real)")
        rows = [(int(r.order_id), int(r.customer_id), r.order_date, r.channel, float(r.amount))
                for r in orders.itertuples()]
        rows.append((again(int(repeated["order_id"])), int(repeated["customer_id"]), DAY, repeated["channel"],
                     float(repeated["amount"])))
        con.executemany("insert into orders values (?, ?, ?, ?, ?)", rows)
        pd.DataFrame({"customer_id": range(1, 11)}).to_sql("customers", con, index=False)
        _totals(orders).to_sql("control_totals", con, index=False)
        con.commit()
    finally:
        con.close()
    return db, len(orders)


def _patrol(db, out):
    return main(["patrol", "--sqlite", str(db), "--table", "orders", "--ref-table", "customers",
                 "--manifest-table", "control_totals", "--key", "order_id", "--date", "order_date",
                 "--skip-metadata-check", "--out", str(out)])


def test_a_key_stored_as_a_number_and_as_text_is_one_key(tmp_path, capsys):
    db, n = _warehouse(tmp_path, again=str)
    out = tmp_path / "rep"
    assert _patrol(db, out) == 0
    printed = capsys.readouterr()
    assert "holds both numbers and text" in printed.err
    assert "'order_id'" in printed.err
    incidents = list(csv.DictReader(open(out / "incidents.csv", encoding="utf-8")))
    assert [(r["partition"], r["decision"], r["action"]) for r in incidents] == [(DAY, "auto-fixed", "dedupe")]
    assert "duplicate_keys" in incidents[0]["problems"]
    fixed = pd.read_csv(out / "fixed_version.csv")
    assert len(fixed) == n
    assert not fixed["order_id"].duplicated().any()


def test_a_key_column_of_one_type_is_left_as_it_is(tmp_path, capsys):
    db, n = _warehouse(tmp_path, again=int)
    out = tmp_path / "rep"
    assert _patrol(db, out) == 0
    assert "holds both numbers and text" not in capsys.readouterr().err
    incidents = list(csv.DictReader(open(out / "incidents.csv", encoding="utf-8")))
    assert [(r["partition"], r["decision"], r["action"]) for r in incidents] == [(DAY, "auto-fixed", "dedupe")]
    assert len(pd.read_csv(out / "fixed_version.csv")) == n


def test_text_that_only_looks_like_the_key_is_not_merged(tmp_path, capsys):
    """'0224' is a different key from 224: the day goes to a person and nothing is removed on its own."""
    db, n = _warehouse(tmp_path, again=lambda k: f"0{k}")
    out = tmp_path / "rep"
    assert _patrol(db, out) == 0
    assert "holds both numbers and text" in capsys.readouterr().err
    incidents = list(csv.DictReader(open(out / "incidents.csv", encoding="utf-8")))
    assert [(r["partition"], r["decision"]) for r in incidents] == [(DAY, "escalate")]
    assert "duplicate_keys" not in incidents[0]["problems"]
    assert len(pd.read_csv(out / "fixed_version.csv")) == n + 1


def test_a_reference_column_of_mixed_types_still_matches_the_reference_table():
    orders = _orders()
    mixed = orders.astype({"customer_id": object})
    mixed.loc[mixed.index[::7], "customer_id"] = mixed["customer_id"][::7].map(str)
    refs = pd.DataFrame({"customer_id": range(1, 11)})
    mapping = Mapping(key="order_id", date="order_date", category=None)
    result = patrol(mixed, refs, _totals(orders), mapping)
    assert result.incidents == []  # no customer is reported as unknown
    assert any("reference column 'customer_id'" in note for note in result.notes)


def test_mixes_text_only_when_text_sits_next_to_another_type():
    assert _mixes_text(pd.Series([224, "224"], dtype=object))
    assert _mixes_text(pd.Series([224.0, "A1", None], dtype=object))
    assert not _mixes_text(pd.Series(["224", "A1", None], dtype=object))
    assert not _mixes_text(pd.Series([224, 225]))
    assert not _mixes_text(pd.Series([224, 225.5, None], dtype=object))


def test_same_key_type_turns_every_column_to_text_or_none():
    numbers, text = pd.Series([224, 225]), pd.Series(["a", "b"], dtype=object)
    (a, b), changed = _same_key_type([numbers, text])
    assert not changed and a is numbers and b is text
    mixed = pd.Series([224, "224", 225.0, None], dtype=object)
    (a, b), changed = _same_key_type([mixed, numbers])
    assert changed
    assert list(a[:3]) == ["224", "224", "225"] and pd.isna(a[3])
    assert list(b) == ["224", "225"]
