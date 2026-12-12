# Daily patrol from a Prefect flow

[dataranger_patrol.py](dataranger_patrol.py) runs a DataRanger patrol as a Prefect flow. It has two tasks:

- `make-demo-db` builds the demo DuckDB database from [`examples/scheduled/make_demo_db.py`](../scheduled/make_demo_db.py). Skip it (`use_demo=False`) when you patrol your own tables.
- `patrol` runs `dataranger patrol ... --json --fail-on-escalate`. Exit code 2 means an incident needs a person, so the task raises an error and Prefect marks the flow run as `Failed`. Clean runs (exit code 0) succeed and return the JSON summary.

Each run writes its reports to `<report dir>/<run date>/` (`dashboard.html`, `audit.jsonl`, `incidents.csv`, and `fixed_version.csv`).

## Run it on the demo data

No credentials or Prefect server are required to run the flow once locally:

```bash
python -m venv .venv && source .venv/bin/activate
pip install prefect dataranger
export DATARANGER_REPORT_DIR="$PWD/patrol-reports"
python examples/prefect/dataranger_patrol.py
```

The demo data has planted problems, so the flow run ends in `Failed` with exit code 2, and the report folder is still written under `patrol-reports/<today>/`. That failure is the escalation signal working; on clean data the flow run completes cleanly.

## Point it at your own tables and run on a schedule

1. Pass `use_demo=False` and your own `db_path`, `table`, `ref_table`, `manifest_table`, and `category` (or edit the defaults in `dataranger_patrol.py`, or swap the CLI flags for `--snowflake` / `--dbt-model` as in the [scheduled example](../scheduled/README.md#point-it-at-real-tables)).
2. To run on a daily schedule (default `06:17 UTC`), start a Prefect server (`prefect server start`) and serve the flow:

```bash
python examples/prefect/dataranger_patrol.py --serve
```

Adjust the `cron` expression in `dataranger_patrol.serve(...)` to run after your nightly load, and set `DATARANGER_REPORT_DIR` to a folder your worker can write to.
