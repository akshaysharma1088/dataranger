"""A daily DataRanger patrol as a Dagster asset, asset check, and schedule.

The ``dataranger_patrol`` asset runs ``dataranger patrol --json --fail-on-escalate`` and keeps each
run's reports in ``<report dir>/<run date>/``, so the ``dashboard.html`` for any day can be opened
later. The ``patrol_escalation_check`` asset check passes when DataRanger exits with code 0 and
fails (``AssetCheckResult(passed=False, ...)``) when DataRanger exits with code 2 (an incident needs
a person). Unexpected non-zero exit codes raise ``RuntimeError``.

It patrols the demo data from ``examples/scheduled/make_demo_db.py`` by default, so it needs no
credentials. To patrol your own tables, set ``use_demo=False`` in ``PatrolConfig`` and point
``dataranger patrol`` at your warehouse or DuckDB file.
"""

import argparse
from datetime import date
import json
import os
from pathlib import Path
import subprocess
import sys

from dagster import (
    AssetCheckResult,
    AssetCheckSeverity,
    AssetExecutionContext,
    AssetSelection,
    Config,
    Definitions,
    ScheduleDefinition,
    asset,
    asset_check,
    define_asset_job,
    materialize,
)

# Where the run folders go. Set DATARANGER_REPORT_DIR to keep them somewhere else.
REPORT_DIR = Path(os.environ.get("DATARANGER_REPORT_DIR", str(Path.home() / "dataranger-reports")))
MAKE_DEMO_DB = Path(__file__).resolve().parents[1] / "scheduled" / "make_demo_db.py"


class PatrolConfig(Config):
    """Runtime configuration for the DataRanger Dagster patrol asset."""

    db_path: str | None = None
    table: str = "transactions"
    ref_table: str = "customers"
    manifest_table: str = "control_totals"
    category: str | None = "category"
    report_dir: str | None = None
    run_date: str | None = None
    use_demo: bool = True


def make_demo_db(db_path: Path) -> Path:
    """Build a fresh demo DuckDB database (the helper refuses to overwrite an existing file)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)
    subprocess.run([sys.executable, str(MAKE_DEMO_DB), str(db_path)], check=True)
    return db_path


def run_patrol(
    db_path: Path,
    out_dir: Path,
    table: str = "transactions",
    ref_table: str = "customers",
    manifest_table: str = "control_totals",
    category: str | None = "category",
    logger=None,
) -> dict:
    """Run ``dataranger patrol --json --fail-on-escalate`` and return the parsed result."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "dataranger.cli",
        "patrol",
        "--db",
        str(db_path),
        "--table",
        table,
        "--ref-table",
        ref_table,
        "--manifest-table",
        manifest_table,
        "--out",
        str(out_dir),
        "--json",
        "--fail-on-escalate",
    ]
    if category:
        cmd.extend(["--category", category])

    result = subprocess.run(cmd, capture_output=True, text=True)
    if logger is not None:
        if result.stdout.strip():
            logger.info(result.stdout.strip())
        if result.stderr.strip():
            logger.warning(result.stderr.strip())

    summary: dict = {}
    if result.stdout.strip():
        try:
            summary = json.loads(result.stdout)
        except json.JSONDecodeError:
            summary = {}

    if result.returncode not in (0, 2):
        raise RuntimeError(f"DataRanger patrol failed with exit code {result.returncode}: {result.stderr.strip()}")

    return {
        "returncode": result.returncode,
        "out_dir": str(out_dir),
        "summary": summary,
    }


@asset(name="dataranger_patrol")
def dataranger_patrol(context: AssetExecutionContext, config: PatrolConfig) -> dict:
    """Materialize a daily DataRanger patrol and write dated reports under ``<report dir>/<run date>/``."""
    base_dir = Path(config.report_dir) if config.report_dir is not None else REPORT_DIR
    day = config.run_date or date.today().isoformat()
    out_dir = base_dir / day
    target_db = Path(config.db_path) if config.db_path is not None else base_dir / "demo.duckdb"
    if config.use_demo:
        target_db = make_demo_db(target_db)
    return run_patrol(
        db_path=target_db,
        out_dir=out_dir,
        table=config.table,
        ref_table=config.ref_table,
        manifest_table=config.manifest_table,
        category=config.category,
        logger=context.log,
    )


@asset_check(asset=dataranger_patrol, description="Fail when DataRanger escalates incidents (exit code 2).")
def patrol_escalation_check(dataranger_patrol: dict) -> AssetCheckResult:
    """Pass on exit code 0 and fail when DataRanger exits with code 2 (human escalation required)."""
    returncode = dataranger_patrol.get("returncode", 0)
    out_dir = dataranger_patrol.get("out_dir", "")
    if returncode == 2:
        return AssetCheckResult(
            passed=False,
            severity=AssetCheckSeverity.ERROR,
            description=(
                f"DataRanger patrol escalated incidents for human review (exit code 2). Report written to {out_dir}"
            ),
            metadata={"returncode": returncode, "out_dir": out_dir},
        )
    return AssetCheckResult(
        passed=True,
        description=f"DataRanger patrol completed cleanly (exit code {returncode}). Report written to {out_dir}",
        metadata={"returncode": returncode, "out_dir": out_dir},
    )


daily_patrol_job = define_asset_job(
    name="daily_patrol_job",
    selection=AssetSelection.assets(dataranger_patrol),
)

daily_patrol_schedule = ScheduleDefinition(
    name="daily_patrol_schedule",
    job=daily_patrol_job,
    cron_schedule="17 6 * * *",
)

defs = Definitions(
    assets=[dataranger_patrol],
    asset_checks=[patrol_escalation_check],
    jobs=[daily_patrol_job],
    schedules=[daily_patrol_schedule],
)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Materialize the DataRanger Dagster patrol on demo data.")
    parser.parse_args()
    result = materialize([dataranger_patrol, patrol_escalation_check])
    failed_checks = [ev for ev in result.get_asset_check_evaluations() if not ev.passed]
    if failed_checks:
        sys.exit(2)
