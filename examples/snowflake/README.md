# Patrol a Snowflake table

Load DataRanger's demo data into a Snowflake account and patrol it. A free trial account is enough.

```bash
pip install "dataranger[snowflake]"

export SNOWFLAKE_ACCOUNT=ORGNAME-ACCOUNTNAME     # Snowsight: your name, Account, View account details
export SNOWFLAKE_USER=your_login_name
export SNOWFLAKE_PASSWORD='your password'
export SNOWFLAKE_ROLE=ACCOUNTADMIN               # any role that may create a database
export SNOWFLAKE_WAREHOUSE=COMPUTE_WH

python examples/snowflake/load_demo.py
dataranger patrol --snowflake --table DATARANGER_DEMO.PUBLIC.PAYMENTS \
    --ref-table DATARANGER_DEMO.PUBLIC.CUSTOMERS --manifest-table DATARANGER_DEMO.PUBLIC.CONTROL_TOTALS \
    --category category --days 45
```

On Windows PowerShell, set each value with `$env:SNOWFLAKE_ACCOUNT = "..."` instead of `export`.

The loader creates the database `DATARANGER_DEMO` with three tables in its `PUBLIC` schema: `PAYMENTS` (about 24,000 rows with planted problems), `CUSTOMERS` and `CONTROL_TOTALS`. The patrol prints one line, about 30 incidents split into fixed, left alone and for a person, and writes `dataranger-report/dashboard.html`.

The patrol itself only reads: three `SELECT` statements tagged `dataranger`, which you can see under Monitoring, Query History in Snowsight.

Remove the demo afterwards:

```sql
drop database DATARANGER_DEMO;
```

## Try a fix on a clone

`try_safe_apply.py` runs the first two steps of safe apply (#96) on the demo data: it patrols, clones `PAYMENTS`, replays the proven fixes on the clone, reads the fixed days back and holds them to the control totals, then confirms the patrolled table did not change.

```bash
python examples/snowflake/try_safe_apply.py
```

On a Snowflake account (X-Small warehouse, 28 November 2026) it printed:

```
Patrol: 36 incidents, 4 with a proven fix: 2026-10-16, 2026-10-23, 2026-10-26, 2026-11-03
Clone: DATARANGER_DEMO.PUBLIC.PAYMENTS__DATARANGER_2FAE99BC  (14 rows deleted, 60 duplicates resolved, 0 amounts updated, 21 statements)
  2026-10-16: 434 rows, gap 0.0000 (threshold 0.0135)  pass
  2026-10-23: 461 rows, gap 0.0125 (threshold 0.0135)  pass
  2026-10-26: 466 rows, gap 0.0000 (threshold 0.0135)  pass
  2026-11-03: 401 rows, gap 0.0000 (threshold 0.0135)  pass
Clone check: PASSED
Patrolled table: 23,711 rows totalling 4,275,624.27 before, 23,711 rows totalling 4,275,624.27 after: unchanged
Clone table:     23,637 rows
```

Your dates will differ, because the demo data is generated relative to the day you load it. The script opens one session, so a multi-factor login needs one code, which it asks for. It needs a role that may create a table in the schema. The clone is made with `COPY GRANTS`, so it carries the same privileges as the table it was cloned from. The clone is left for you to look at; the last line printed is the statement that drops it. Swapping the clone in (#99) and rolling back (#100) are not built yet.

## Signing in

- **Password**, as above.
- **Multi-factor login**: also set `SNOWFLAKE_AUTHENTICATOR=username_password_mfa` and put the current code from your authenticator app in `SNOWFLAKE_PASSCODE`. The code must come from an authenticator app; a passkey works in the browser but cannot sign a script in. If Snowflake answers "Multi-factor authentication is required for this account", add an authenticator app under your profile's multi-factor settings in Snowsight.
- **Key pair**, for scheduled jobs: set `SNOWFLAKE_PRIVATE_KEY_PATH` (and `SNOWFLAKE_PRIVATE_KEY_PASSPHRASE` if the key has one) instead of a password.
- **Named connection**: `dataranger patrol --snowflake prod ...` uses the connection `prod` from `~/.snowflake/connections.toml`.

`SNOWFLAKE_AUTHENTICATOR=externalbrowser` works only when the account has single sign-on set up; a trial account does not.

## Your own tables

Point `--table`, `--ref-table` and `--manifest-table` at your tables and map your columns with `--key`, `--reference`, `--ref-key`, `--date`, `--segment` and `--amount`. Column names are matched without regard to case. A read-only role is enough.

The control totals are what the source system says it sent: one row per day and segment, plus a `*` row for the whole day, with `n` (row count) and `amount` (sum). Build them from the source or landing data, not from the fact table you are checking.
