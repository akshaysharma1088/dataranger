"""Exercise the Prefect example flow on clean and escalating data."""

from __future__ import annotations

import ast
from datetime import date
import importlib.util
import logging
from pathlib import Path
import sys
import types

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
FLOW_PATH = ROOT / "examples" / "prefect" / "dataranger_patrol.py"


def _load_flow_module(name: str, use_stub_prefect: bool):
    saved_prefect = sys.modules.get("prefect")
    if use_stub_prefect:
        stub = types.ModuleType("prefect")

        def _decorator(*_args, **_kwargs):
            def _wrap(fn):
                return fn

            return _wrap

        stub.flow = _decorator
        stub.task = _decorator
        stub.get_run_logger = lambda: logging.getLogger("prefect-stub")
        sys.modules["prefect"] = stub

    try:
        spec = importlib.util.spec_from_file_location(name, FLOW_PATH)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if use_stub_prefect:
            if saved_prefect is None:
                sys.modules.pop("prefect", None)
            else:
                sys.modules["prefect"] = saved_prefect


def _write_clean_db(db_path: Path) -> None:
    today = date.today().isoformat()
    with duckdb.connect(str(db_path)) as con:
        con.execute(
            f"""
            create table transactions as
            select 1 as txn_id, 10 as customer_id, DATE '{today}' as txn_date,
                   'card' as channel, 'retail' as category, 10.0 as amount
            union all
            select 2, 11, DATE '{today}', 'p2p', 'retail', 20.0;
            create table customers as
            select 10 as customer_id union all select 11;
            create table control_totals as
            select DATE '{today}' as txn_date, 'card' as channel, 1 as n, 10.0 as amount
            union all select DATE '{today}', 'p2p', 1, 20.0
            union all select DATE '{today}', '*', 2, 30.0;
            """
        )


def test_prefect_example_parses():
    tree = ast.parse(FLOW_PATH.read_text(encoding="utf-8"))
    defs = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    assert {"make_demo_db", "run_patrol", "dataranger_patrol"}.issubset(defs)


def test_prefect_example_clean_and_escalation_with_stub(tmp_path):
    mod = _load_flow_module("prefect_example_stub", use_stub_prefect=True)

    clean_db = tmp_path / "clean.duckdb"
    _write_clean_db(clean_db)
    summary = mod.dataranger_patrol(
        db_path=clean_db,
        report_dir=tmp_path / "reports",
        run_date="2026-12-01",
        use_demo=False,
    )
    assert isinstance(summary, dict)
    assert (tmp_path / "reports" / "2026-12-01" / "dashboard.html").is_file()

    with pytest.raises(RuntimeError, match="exit code 2"):
        mod.dataranger_patrol(
            db_path=tmp_path / "demo.duckdb",
            report_dir=tmp_path / "reports",
            run_date="2026-12-02",
            use_demo=True,
        )
    assert (tmp_path / "reports" / "2026-12-02" / "dashboard.html").is_file()
    assert (tmp_path / "reports" / "2026-12-02" / "audit.jsonl").is_file()


def test_prefect_example_real_prefect(tmp_path):
    pytest.importorskip("prefect")
    mod = _load_flow_module("prefect_example_real", use_stub_prefect=False)

    clean_db = tmp_path / "clean.duckdb"
    _write_clean_db(clean_db)
    summary = mod.dataranger_patrol(
        db_path=clean_db,
        report_dir=tmp_path / "reports",
        run_date="2026-12-01",
        use_demo=False,
    )
    assert isinstance(summary, dict)
    assert (tmp_path / "reports" / "2026-12-01" / "dashboard.html").is_file()

    with pytest.raises(RuntimeError, match="exit code 2"):
        mod.dataranger_patrol(
            db_path=tmp_path / "demo.duckdb",
            report_dir=tmp_path / "reports",
            run_date="2026-12-02",
            use_demo=True,
        )
    assert (tmp_path / "reports" / "2026-12-02" / "dashboard.html").is_file()
    assert (tmp_path / "reports" / "2026-12-02" / "audit.jsonl").is_file()
