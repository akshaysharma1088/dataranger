# Exit codes and report files

Reference for the process exit codes returned by `dataranger` and the files written to the report folder (`dataranger-report` by default, or the path passed to `--out`).

## Exit codes

| Code | Meaning | When it happens |
| --- | --- | --- |
| `0` | Success | `patrol` finished with no escalated incidents, or without `--fail-on-escalate`. Also returned on success by `demo`, `totals`, `calibrate`, `bench`, `note`, `plan`, and `mcp`. |
| `1` | Runtime or input error | Missing or unreadable input files, missing mapped columns, empty facts table, invalid `--labels` file in `calibrate`, `totals` trailer mismatch/error, or invalid `note` arguments. |
| `2` | Escalation gate triggered or CLI usage error | `patrol --fail-on-escalate` when one or more incidents have `decision == "escalate"` (report files are still written before exiting), or invalid CLI flags / missing required arguments from `argparse`. |

!!! note "Webhook notifications"
    If `--notify-webhook` (or `DATARANGER_WEBHOOK`) fails to post, `dataranger` prints a note to `stderr` and keeps the patrol's exit code (`0` or `2`).

### Handling exit codes in CI

```bash
set +e
dataranger patrol --dbt-model fct_payments --days 7 --quiet --fail-on-escalate --out patrol-report
rc=$?
set -e

case "$rc" in
  0) echo "Patrol clean or all incidents auto-fixed." ;;
  2) echo "Patrol found escalated incidents; inspect patrol-report/dashboard.html." ;;
  *) echo "Patrol failed with runtime/input error ($rc)." ; exit "$rc" ;;
esac
```

## Report files

By default, `patrol` and `demo` write their outputs to `dataranger-report/` (override with `--out DIR`). Input tables are never modified in place.

| File | When written | Contents |
| --- | --- | --- |
| `dashboard.html` | Always (`patrol`, `demo`) | Self-contained HTML morning report showing detected incidents, candidate repairs, verification against control totals, and escalations. |
| `audit.jsonl` | Always (`patrol`, `demo`) | One JSON line per incident with evidence, candidate fixes, and the chosen decision. Used by `dataranger calibrate --audit` and MCP inspection tools. |
| `incidents.csv` | Always (`patrol`, `demo`) | One row per incident for spreadsheets and scripts. Columns: `partition`, `problems`, `decision`, `action`, `tier`, `residual`, plus `runbook` when `--runbooks` is passed. Whole-table incidents use `(whole table)` as `partition`. |
| `fixed_version.csv` | When a verified fix is produced | A copy of the table with verified repairs applied, for review or downstream loading. |
| `metadata.csv` | When metadata checks run | Column-level metadata/definition coverage and check results. |
| `resolutions.jsonl` | Appended by `dataranger note` | One JSON line per recorded human resolution (`partition`, `decision`, `checked`, `timestamp`). |

### Markdown job summary (`--summary-md`)

Pass `--summary-md FILE` to `dataranger patrol` to append a concise Markdown summary (for example, `$GITHUB_STEP_SUMMARY` in GitHub Actions) alongside the report folder.
