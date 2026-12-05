# Security and privacy

## What data leaves your machine

None of your data, in normal use.

- **Patrols** run three read-only `SELECT` statements against your warehouse (or read your files),
  do all the work locally, and write the report to a folder you choose. Input tables are never
  modified; fixes are written to a new version.
- **The MCP server** runs on your machine over stdio and exposes read-only tools. Warehouse
  credentials stay in your environment and are never tool arguments.
- **Runbooks** (`--runbooks`) are read from the folder you name and searched on your machine. Their text is copied into the report files and nowhere else.
- **No telemetry.** DataRanger does not report usage anywhere.
- **The dashboard** is a single HTML file. When you open it, your browser fetches two web fonts from
  Google Fonts; no data is sent with that request.
- **Language models are optional** and used only by the benchmark scripts, never by a patrol. They
  call the endpoint you configure, such as a local Ollama server, and receive incident summaries
  (row counts, totals, medians and alert names per day and segment), never raw rows.
- **The real-data benchmarks** download public research datasets the first time you run them.

## What reconciliation can and cannot prove

Checking that a partition's row count and amount match the source's control totals (`n` and `amount`) proves the partition has the right number of rows and the right total value. It does not prove each row is right: two rows can swap values and the count and sum stay exactly the same. For example, if a partition's amounts for two transactions are swapped between rows, `n` and `amount` are unchanged, so an ordinary patrol reports it as clean.

To catch that kind of error, publish extra control measures alongside `n` and `amount` on the control-totals table's whole-day (`*`) row:

- `hash_total`: the sum of a stable hash of each row's key and amount. When a day's row count and amount match the control totals exactly, its hash total must match exactly too, so a value swapped between two rows fails the day whatever its size. When rows are missing or extra, an exact match is impossible and the hash total is compared as a fraction, like `n` and `amount`.
- `distinct_<column>`: a distinct count of one of your columns, named as you name it, for example `distinct_customer_id`.
- `min_amount` / `max_amount`: the smallest and largest amount for the day.

DataRanger reads whichever of these columns are present on the manifest, from files, DuckDB and warehouse sources alike, and folds them into the same gap-to-source check automatically; a manifest with none of them behaves exactly as before.

`dataranger totals` can write them for you, so there is nothing to publish by hand: `--key payment_id` adds `hash_total`, `--extras min_max` adds `min_amount` and `max_amount`, and `--distinct customer_id` adds `distinct_customer_id` (repeat `--distinct` for more columns). `--extras hash_total,min_max` is the same as `--key` plus `--extras min_max`. Without these flags the output is as before.

One limit remains: a swap on a day whose control totals are also short of late rows cannot be seen with one hash total per day, because the count and amount do not match there and the hash total is only compared as a fraction. A second, finer control-totals cut (per channel *and* category, for example) catches a swap between two rows in different categories of the same channel; DataRanger's benchmark can publish this with `category_totals=True`.

Report vulnerabilities using the [security policy](https://github.com/akshaysharma1088/dataranger/blob/main/SECURITY.md). Never post credentials or proprietary records in public issues.
