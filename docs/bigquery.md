# Patrol BigQuery without dbt

Install the optional client with `pip install "dataranger[bigquery]"`.
Set up Application Default Credentials for the Google Cloud project that will
run the jobs. For local development you can use
`gcloud auth application-default login`. The identity needs permission to
create query jobs and read the three tables. The client uses its default
project for billing even when you qualify a table with a different project.

Start with a small, date-partitioned dataset. Replace the names below with
your facts, customer reference and control totals tables.

```bash
dataranger patrol --bigquery \
  --table my-project.shop.sales \
  --ref-table my-project.shop.customers \
  --manifest-table my-project.shop.totals \
  --days 7 --maximum-bytes-billed 50000000 --out report
```

Open `report/dashboard.html` to see the results. In BigQuery job history,
look for three SELECT jobs labelled `application=dataranger`. Each job has
its own billing limit. The example allows up to 50,000,000 bytes per query,
or 150,000,000 across three queries. The default is 1,000,000,000 bytes
**per query**. A rejected query stops the patrol. Earlier jobs may still
incur charges.

- Use plain `dataset.table` or `project.dataset.table` names. The connector
  adds backticks. Project IDs can contain hyphens.
- `--days 7` includes today and the previous six days. The date predicate
  applies to the facts and totals queries. The reference query reads all
  distinct keys. Without partition pruning, a date filter may still scan
  the whole table.
- Use the usual column flags such as `--date txn_date` and `--amount amount`.
  Direct BigQuery patrols skip the metadata check. For dbt targets, keep
  using the profile's `maximum_bytes_billed` setting.

## Verification

Tested offline with a stand-in BigQuery client in
`tests/test_bigquery_source.py`. The tests inspect the SQL and job settings,
generate a dashboard and simulate a billing rejection. No live Google Cloud
project or billable query was used.
