"""A daily DataRanger patrol as a Prefect flow.

The patrol task fails when DataRanger exits with code 2 (an incident needs a person) and succeeds
otherwise. Each run keeps its reports in its own folder, ``<report dir>/<run date>/``, so the
``dashboard.html`` for any day can be opened later.

It patrols the demo data from ``examples/scheduled/make_demo_db.py``, so it needs no credentials. To
patrol your own tables, pass ``use_demo=False`` (or remove the ``make_demo_db`` task) and point
``dataranger patrol`` at your warehouse or DuckDB file.
"""

from __future__ import annotations

import argparse
from datetime import date
import json
import os
from pathlib import Path
import subprocess
import sys

from prefect import flow, get_run_logger, task

# Where the run folders go. Set DATARANGER_REPORT_DIR to keep them somewhere else.
REPORT_DIR = Path(os.environ.get("DATARANGER_REPORT_DIR", str(Path.home() / "dataranger-reports")))
MAKE_DEMO_DB = Path(__file__).resolve().parents[1] / "scheduled" / "make_demo_db.py"


@task(name="make-demo-db")
def make_demo_db(db_path: Path) -> Path:
    """Build a fresh demo DuckDB database (the helper refuses to overwrite an existing file)."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    db_path.unlink(missing_ok=True)
    subprocess.run([sys.executable, str(MAKE_DEMO_DB), str(db_path)], check=True)
    return db_path


@task(name="patrol")
def run_patrol(
    db_path: Path,
    out_dir: Path,
    table: str = "transactions",
    ref_table: str = "customers",
    manifest_table: str = "control_totals",
    category: str | None = "category",
) -> dict:
    """Run ``dataranger patrol --fail-on-escalate`` and fail the task on exit code 2 or errors."""
    logger = get_run_logger()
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

    # Exit code 2 means an incident needs a person; fail the Prefect task so the flow run alerts.
    if result.returncode == 2:
        raise RuntimeError(
            f"DataRanger patrol escalated incidents for human review (exit code 2). Report written to {out_dir}"
        )
    if result.returncode != 0:
        raise RuntimeError(f"DataRanger patrol failed with exit code {result.returncode}: {result.stderr.strip()}")
    return summary


@flow(name="dataranger-patrol")
def dataranger_patrol(
    db_path: str | Path | None = None,
    table: str = "transactions",
    ref_table: str = "customers",
    manifest_table: str = "control_totals",
    category: str | None = "category",
    report_dir: str | Path | None = None,
    run_date: str | None = None,
    use_demo: bool = True,
) -> dict:
    """Patrol the target tables once and fail the flow run if an incident requires escalation."""
    base_dir = Path(report_dir) if report_dir is not None else REPORT_DIR
    day = run_date or date.today().isoformat()
    out_dir = base_dir / day
    target_db = Path(db_path) if db_path is not None else base_dir / "demo.duckdb"
    if use_demo:
        target_db = make_demo_db(target_db)
    return run_patrol(
        db_path=target_db,
        out_dir=out_dir,
        table=table,
        ref_table=ref_table,
        manifest_table=manifest_table,
        category=category,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run or serve the DataRanger Prefect patrol flow.")
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Serve the flow on a daily schedule (06:17 UTC) instead of running once now.",
    )
    args = parser.parse_args()
    if args.serve:
        dataranger_patrol.serve(name="daily-patrol", cron="17 6 * * *")
    else:
        dataranger_patrol()
