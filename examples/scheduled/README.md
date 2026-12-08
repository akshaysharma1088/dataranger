# Scheduled patrol with GitHub Actions

[patrol.yml](patrol.yml) runs a daily patrol on generated demo data, then saves
`dashboard.html` and `audit.jsonl` together as a downloadable artifact. It uses
the released DataRanger 0.3.0 package, Python 3.12 and no credentials or paid API.
The job has a ten-minute timeout and keeps artifacts for seven days.

## Set up

1. In your repository, keep [make_demo_db.py](make_demo_db.py) at
   `examples/scheduled/make_demo_db.py` and copy `patrol.yml` to
   `.github/workflows/dataranger-patrol.yml`.
2. Commit both files to your default branch and enable GitHub Actions. The YAML
   under `examples/scheduled/` is only a template; it does not activate a schedule.
3. Open **Actions → Nightly DataRanger patrol → Run workflow** for a first run.
   Once enabled, the schedule requests a run each day at 06:17 UTC. Change the
   cron expression to a time after your nightly load. GitHub runs schedules from
   the default branch and may delay them; the schedule does not wait for your
   load to finish. See [GitHub's schedule documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).
4. Download `dataranger-patrol-<run-id>` from the run's **Artifacts** section,
   extract it, and open `dashboard.html`. Keep `audit.jsonl` beside it so the
   dashboard's audit link works.

## Try the same commands locally

From the repository root, with Python 3.12 available:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install dataranger==0.3.0
python examples/scheduled/make_demo_db.py /tmp/dataranger-demo.duckdb
dataranger patrol --db /tmp/dataranger-demo.duckdb \
    --table transactions --ref-table customers --manifest-table control_totals \
    --category category --out patrol-report
```

Choose a fresh database path on each local run; the helper refuses to overwrite
an existing file. It exports the same generated tables and planted problems used
by `dataranger demo` (seed 7, 60 days). The `patrol` CLI has no source-row input
for backfills, so it may escalate incidents that `demo` can repair.

Some incidents intentionally need review. A successful job means the patrol
completed, not that the data is clean. To fail a job when review is needed, add
`--fail-on-escalate` to the `patrol` command (exit code 2). The upload step uses
`always()` so reports are still uploaded when the patrol returns that status.
Other command failures also fail the job; an upload with no report files fails.
The file check requires both reports and allows an empty audit for a clean patrol.

## Point it at real tables

Replace **Generate demo tables** with a step that makes a consistent DuckDB
snapshot available on the runner after the load completes. Replace the patrol
command with your database path, table names and column mapping, for example:

```bash
dataranger patrol --db warehouse.duckdb \
    --table payments --ref-table customers --manifest-table control_totals \
    --key payment_id --reference customer_id --ref-key customer_id \
    --date booking_date --segment channel --amount amount --out patrol-report
```

The fact table needs a unique row key, reference key, date, segment and amount.
The reference table supplies valid reference keys. The control-totals table must
come from the source system, independently of the potentially faulty fact table:
one row per date and segment, plus a `*` segment row for each day's totals. In the
example above its columns are `booking_date`, `channel`, `n` (row count) and
`amount` (sum). Add `--category` if your fact table has a category column.

You can also use exported files; see the [main README](../../README.md#try-it)
for file inputs and calibration. The default repair threshold comes from the
benchmark; calibrate it on reviewed incidents from your own data before relying
on it for real tables. DataRanger leaves inputs unchanged and writes a separate
`fixed_version.csv`; this workflow uploads only the dashboard and audit log and
does not write repairs back to your warehouse.

If fetching your real data needs credentials, use repository secrets in that
fetch step. Reports can contain sensitive data: choose a repository and artifact
retention policy suitable for your team before uploading them.

## Scheduled patrol with GitLab CI/CD

[gitlab-ci.yml](gitlab-ci.yml) is the same patrol for GitLab. It installs DataRanger
0.9.1 on `python:3.12-slim`, builds the demo database with
[make_demo_db.py](make_demo_db.py), patrols it with `--summary-md` and
`--fail-on-escalate`, and keeps `dashboard.html`, `audit.jsonl` and `summary.md` as
job artifacts for seven days, even when the patrol exits with code 2.

### Set up

1. Keep `make_demo_db.py` at `examples/scheduled/make_demo_db.py` and copy
   `gitlab-ci.yml` to `.gitlab-ci.yml` in your repository (or `include:` it).
2. Open **Build → Pipeline schedules → New schedule**, choose a time after your
   nightly load, and save. The job's `rules` run it only from a
   schedule or a manual **Run pipeline**, not on every push, and they do not
   affect your other jobs. If your `.gitlab-ci.yml` has a custom `stages:` list,
   change the job's `stage: test` to one of your declared stages. GitLab runs schedules
   at the time you set, but a busy runner can delay them.
3. Open the finished job, **Browse** the artifacts, and open `dashboard.html`.
   Keep `audit.jsonl` beside it so the dashboard's audit link works. The job log
   also prints `summary.md`.

### What the demo run looks like

On the generated demo data the patrol finds 37 incidents (6 fixed, 5 checked and
left alone, 26 for a person), prints the summary and exits with code 2. The job has
`allow_failure: exit_codes: 2`, so GitLab shows it as passed with a warning instead
of failed, and the artifacts are still saved. I ran the same commands locally with
DataRanger 0.9.1; I have not run the file on a GitLab runner.

### Point it at your own tables

Replace the `make_demo_db.py` line with a step that makes a consistent DuckDB
snapshot available after your load finishes, and replace the `--table`,
`--ref-table`, `--manifest-table` and column options with your own, as in
[Point it at real tables](#point-it-at-real-tables) above. Then delete the
`allow_failure` block. The job then fails only when an incident needs a person
(exit code 2, from `--fail-on-escalate`), and GitLab's normal pipeline-failure
notifications tell your team. Any other error also fails the job, and an upload
with no report files is caught by the `test` lines before it.

Reports can contain sensitive data. Choose a project and artifact retention that
suits your team, and put database credentials in CI/CD variables, not in the file.
