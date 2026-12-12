"""Exercise the Dagster example asset, asset check, and schedule on clean and escalating data."""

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
ASSET_PATH = ROOT / "examples" / "dagster" / "dataranger_patrol.py"
HAS_DAGSTER = importlib.util.find_spec("dagster") is not None


def _load_dagster_module(name: str, use_stub_dagster: bool):
    saved_dagster = sys.modules.get("dagster")
    if use_stub_dagster:
        stub = types.ModuleType("dagster")

        def _decorator(*_args, **_kwargs):
            def _wrap(fn):
                return fn

            return _wrap

        class _StubConfig:
            def __init__(self, **kwargs):
                for key, value in kwargs.items():
                    setattr(self, key, value)

        class _StubAssetCheckResult:
            def __init__(self, *, passed: bool, severity=None, description: str | None = None, metadata=None):
                self.passed = passed
                self.severity = severity
                self.description = description
                self.metadata = metadata or {}

        class _StubAssetCheckSeverity:
            ERROR = "ERROR"
            WARN = "WARN"

        class _StubAssetSelection:
            @staticmethod
            def assets(*_args, **_kwargs):
                return "assets"

        stub.asset = _decorator
        stub.asset_check = _decorator
        stub.AssetCheckResult = _StubAssetCheckResult
        stub.AssetCheckSeverity = _StubAssetCheckSeverity
        stub.AssetExecutionContext = object
        stub.AssetSelection = _StubAssetSelection
        stub.Config = _StubConfig
        stub.Definitions = lambda **kwargs: types.SimpleNamespace(**kwargs)
        stub.ScheduleDefinition = lambda **kwargs: types.SimpleNamespace(**kwargs)
        stub.define_asset_job = lambda *args, **kwargs: types.SimpleNamespace(args=args, kwargs=kwargs)
        stub.materialize = lambda *args, **kwargs: None
        sys.modules["dagster"] = stub

    try:
        spec = importlib.util.spec_from_file_location(name, ASSET_PATH)
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        if use_stub_dagster:
            if saved_dagster is None:
                sys.modules.pop("dagster", None)
            else:
                sys.modules["dagster"] = saved_dagster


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


def test_dagster_example_parses():
    tree = ast.parse(ASSET_PATH.read_text(encoding="utf-8"))
    func_defs = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    class_defs = {node.name for node in tree.body if isinstance(node, ast.ClassDef)}
    assert {"make_demo_db", "run_patrol", "dataranger_patrol", "patrol_escalation_check"}.issubset(func_defs)
    assert "PatrolConfig" in class_defs


def test_dagster_example_clean_and_escalation_with_stub(tmp_path):
    mod = _load_dagster_module("dagster_example_stub", use_stub_dagster=True)
    ctx = types.SimpleNamespace(log=logging.getLogger("dagster-stub"))

    clean_db = tmp_path / "clean.duckdb"
    _write_clean_db(clean_db)
    clean_cfg = mod.PatrolConfig(
        db_path=str(clean_db),
        report_dir=str(tmp_path / "reports"),
        run_date="2026-12-01",
        use_demo=False,
    )
    clean_result = mod.dataranger_patrol(ctx, clean_cfg)
    assert clean_result["returncode"] == 0
    assert isinstance(clean_result["summary"], dict)
    clean_check = mod.patrol_escalation_check(clean_result)
    assert clean_check.passed is True
    assert (tmp_path / "reports" / "2026-12-01" / "dashboard.html").is_file()

    demo_cfg = mod.PatrolConfig(
        db_path=str(tmp_path / "demo.duckdb"),
        report_dir=str(tmp_path / "reports"),
        run_date="2026-12-02",
        use_demo=True,
    )
    escalation_result = mod.dataranger_patrol(ctx, demo_cfg)
    assert escalation_result["returncode"] == 2
    escalation_check = mod.patrol_escalation_check(escalation_result)
    assert escalation_check.passed is False
    assert "exit code 2" in escalation_check.description
    assert (tmp_path / "reports" / "2026-12-02" / "dashboard.html").is_file()
    assert (tmp_path / "reports" / "2026-12-02" / "audit.jsonl").is_file()


@pytest.mark.skipif(not HAS_DAGSTER, reason="dagster is not installed")
def test_dagster_example_real_dagster(tmp_path):
    from dagster import RunConfig, materialize

    mod = _load_dagster_module("dagster_example_real", use_stub_dagster=False)

    clean_db = tmp_path / "clean.duckdb"
    _write_clean_db(clean_db)
    clean_run = materialize(
        [mod.dataranger_patrol, mod.patrol_escalation_check],
        run_config=RunConfig(
            ops={
                "dataranger_patrol": mod.PatrolConfig(
                    db_path=str(clean_db),
                    report_dir=str(tmp_path / "reports"),
                    run_date="2026-12-01",
                    use_demo=False,
                )
            }
        ),
    )
    assert clean_run.success
    clean_evals = clean_run.get_asset_check_evaluations()
    assert len(clean_evals) == 1
    assert clean_evals[0].passed is True
    assert (tmp_path / "reports" / "2026-12-01" / "dashboard.html").is_file()

    escalation_run = materialize(
        [mod.dataranger_patrol, mod.patrol_escalation_check],
        run_config=RunConfig(
            ops={
                "dataranger_patrol": mod.PatrolConfig(
                    db_path=str(tmp_path / "demo.duckdb"),
                    report_dir=str(tmp_path / "reports"),
                    run_date="2026-12-02",
                    use_demo=True,
                )
            }
        ),
    )
    assert escalation_run.success
    escalation_evals = escalation_run.get_asset_check_evaluations()
    assert len(escalation_evals) == 1
    assert escalation_evals[0].passed is False
    assert (tmp_path / "reports" / "2026-12-02" / "dashboard.html").is_file()
    assert (tmp_path / "reports" / "2026-12-02" / "audit.jsonl").is_file()
