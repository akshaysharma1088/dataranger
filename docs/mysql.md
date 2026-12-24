# MySQL and MariaDB integration

```bash
pip install "dataranger[mysql]"
export DATARANGER_MYSQL_URL="mysql://ranger:password@localhost:3306/shop"
dataranger patrol --mysql --table transactions --ref-table customers \
    --manifest-table control_totals --key txn_id --reference customer_id \
    --date txn_date --segment channel --amount amount --days 45
```

One source covers both servers: the `dataranger[mysql]` extra installs PyMySQL, which talks to MySQL and MariaDB alike, and a URL may start with `mysql://` or `mariadb://`. DataRanger runs three `SELECT` statements and nothing else. The session runs `SET SESSION TRANSACTION READ ONLY` before the first query, so the server refuses a write in it even for `root`, and it names itself `dataranger` in the `program_name` connection attribute, so the connection is easy to spot in the server's process list. Only the mapped columns are selected.

## Credentials

The URL comes from the environment, never from a flag value, so a password cannot land in shell history or in a job log:

- `DATARANGER_MYSQL_URL` is the default, holding a URL such as `mysql://user:password@host:3306/dbname`.
- `--mysql PATROL_MYSQL` reads the variable named there instead, so two environments can coexist.
- A variable that is unset or empty fails with one line naming it, not a traceback, and the URL's password is scrubbed from connection and query errors before anything is printed. That covers a password before the `@` and one given as a `password=` query parameter, in its percent-encoded and decoded forms.

Percent-encode a user name, password or database name that holds `@`, `:`, `/` or `%`, such as `p%40ss` for `p@ss`. The URL may also carry `charset` (default `utf8mb4`), `connect_timeout`, `read_timeout`, `unix_socket` and the TLS options `ssl_ca`, `ssl_cert`, `ssl_key`, `ssl_verify_cert`, `ssl_verify_identity` and `ssl_disabled`, as in `mysql://ranger:password@db.internal/shop?ssl_ca=/etc/ssl/ca.pem`. Any other parameter is refused, so a typo is not silently ignored.

## The window and the tables

`--days` is pushed into the facts and control-totals queries as ``where `<date column>` >= DATE '<cutoff>'``, which both servers compare with `DATE` and `DATETIME` columns, so an index or a partition on that column is used and nothing is read whole and filtered afterwards.

Every table and column name is written in backticks, so a column called `key` or `order` works. A table may be qualified with its database, such as `shop.transactions`, or left bare to use the database named in the URL. MySQL reads `"double quotes"` as a string, so a part given in double quotes is rewritten with backticks; `` `backticks` `` work as given. Column names are matched without regard to case.

A missing table or column fails with the server's own message on one line, such as `MySQL query failed: Table 'shop.transactions' doesn't exist`, as the Postgres source does.

## What is different from the other sources

MySQL and MariaDB have no comment-based metadata reader here, so the metadata check that `--db` and `--snowflake` run is skipped on this path. dbt targets on MySQL or MariaDB are not supported yet; this source reads the tables directly.

## Building control totals from MySQL or MariaDB

```bash
export DATARANGER_MYSQL_URL="mysql://ranger:password@localhost:3306/shop"
dataranger totals --mysql --table raw_transactions --out control_totals.csv
```

Pass `--mysql ENV_VAR` to read a different environment variable. `totals --mysql` runs in a `READ ONLY` session, selects only the needed columns (matching names without regard to case), pushes `--days` into the `SELECT` as ``DATE '<cutoff>'``, scrubs URL passwords from errors, and writes the same control-total layout (`date`, `segment`, `n`, `amount`, with `*` whole-day rows) as `--facts-file`. It supports `--key`, `--extras` (`hash_total`, `min_max`), `--distinct`, and `--days`. Use `--out PATH`; `--out-table` is only for `--db` (DuckDB).

## Tests

The tests stub the driver, so they run without a server. The tests that need a real one are skipped unless `DATARANGER_MYSQL_TEST_URL` or `DATARANGER_MARIADB_TEST_URL` points at a database the URL's user may write to; they create a few small tables there. Two local servers in Docker are enough:

```bash
docker run -d --name dr-mysql -e MYSQL_ROOT_PASSWORD=ranger -e MYSQL_DATABASE=shop -p 3306:3306 mysql:8.4
docker run -d --name dr-mariadb -e MARIADB_ROOT_PASSWORD=ranger -e MARIADB_DATABASE=shop -p 3307:3306 mariadb:11
export DATARANGER_MYSQL_TEST_URL="mysql://root:ranger@127.0.0.1:3306/shop"
export DATARANGER_MARIADB_TEST_URL="mariadb://root:ranger@127.0.0.1:3307/shop"
pytest -q tests/test_mysql_source.py
```
