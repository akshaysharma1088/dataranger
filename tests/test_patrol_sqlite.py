import sqlite3

import pandas as pd

from dataranger.bench import generate, inject
from dataranger.cli import main
from dataranger.connectors import sql
from dataranger.patrol import Mapping


def _sqlite_case(tmp_path, seed=21, n_days=40):
    """The demo warehouse written to a SQLite file: facts, customers and control totals."""
    case = inject(generate(seed, "small", n_days=n_days))
    db = tmp_path / "warehouse.db"
    con = sqlite3.connect(db)
    try:
        for name, frame in (("facts", case.warehouse["transactions"]),
                            ("customers", case.warehouse["customers"]),
                            ("manifest", case.manifest)):
            frame.to_sql(name, con, index=False)
    finally:
        con.close()
    return case, db


def test_cli_patrol_reads_a_sqlite_file(tmp_path, capsys):
    _, db = _sqlite_case(tmp_path)
    out = tmp_path / "rep"
    assert main(["patrol", "--sqlite", str(db), "--table", "facts", "--ref-table", "customers",
                 "--manifest-table", "manifest", "--category", "category",
                 "--skip-metadata-check", "--out", str(out)]) == 0
    assert "fixed" in capsys.readouterr().out
    assert (out / "dashboard.html").exists()
    assert (out / "audit.jsonl").exists()


def test_sqlite_source_leaves_the_file_byte_identical(tmp_path):
    _, db = _sqlite_case(tmp_path, seed=22)
    before = db.read_bytes()
    assert main(["patrol", "--sqlite", str(db), "--table", "facts", "--ref-table", "customers",
                 "--manifest-table", "manifest", "--skip-metadata-check",
                 "--out", str(tmp_path / "rep")]) == 0
    assert db.read_bytes() == before


def test_sqlite_days_cutoff_filters_facts_and_control_totals(tmp_path):
    from dataranger.connectors.sqlite import from_sqlite

    case, db = _sqlite_case(tmp_path, seed=23)
    mp = Mapping(category="category")
    facts, refs, man = from_sqlite(str(db), "facts", "customers", "manifest", mp, days=7)
    since = sql.cutoff(7)
    expected_facts = case.warehouse["transactions"][
        pd.to_datetime(case.warehouse["transactions"]["txn_date"]).dt.date >= since]
    expected_man = case.manifest[pd.to_datetime(case.manifest["txn_date"]).dt.date >= since]
    assert len(facts) == len(expected_facts)
    assert len(man) == len(expected_man)
    assert len(refs) == len(case.warehouse["customers"])


def test_sqlite_path_with_a_space_and_a_hash(tmp_path):
    folder = tmp_path / "a folder #1"
    folder.mkdir()
    _, db = _sqlite_case(folder, seed=24)
    assert main(["patrol", "--sqlite", str(db), "--table", "facts", "--ref-table", "customers",
                 "--manifest-table", "manifest", "--skip-metadata-check",
                 "--out", str(tmp_path / "rep")]) == 0
