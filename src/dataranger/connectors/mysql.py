"""Read a patrol's own three tables straight from MySQL or MariaDB. Read-only: SELECT statements, nothing else.

Needs a MySQL driver: pip install "dataranger[mysql]" (PyMySQL, which talks to MySQL and MariaDB alike).
The session runs SET SESSION TRANSACTION READ ONLY before any query and names itself dataranger in the
program_name connection attribute, so the server refuses a write in the session, whatever the user may do.
"""
from __future__ import annotations

import os
from datetime import date as _date
from urllib.parse import unquote, urlsplit

import duckdb
import pandas as pd

from . import sql
# The #220 scrub, shared with the Postgres source: a URL's password before the `@` and in a `password`
# query parameter, in its percent-encoded and decoded forms, longest first.
from .postgres import _secrets_of

INSTALL = 'A MySQL or MariaDB source needs a MySQL driver: pip install "dataranger[mysql]"'

# The URL of `patrol --mysql`. An environment variable, never a flag value, so a password cannot land in
# shell history or a job log.
URL_ENV = "DATARANGER_MYSQL_URL"

SCHEMES = ("mysql", "mariadb", "mysql+pymysql", "mariadb+pymysql")

# URL query parameter -> PyMySQL connection argument. `password` is read too, and scrubbed like the one
# before the `@`; anything else is refused, so a typo is not silently ignored.
QUERY_ARGS = {
    "charset": "charset", "connect_timeout": "connect_timeout", "read_timeout": "read_timeout",
    "unix_socket": "unix_socket", "ssl_ca": "ssl_ca", "ssl_cert": "ssl_cert", "ssl_key": "ssl_key",
    "ssl_verify_cert": "ssl_verify_cert", "ssl_verify_identity": "ssl_verify_identity",
    "ssl_disabled": "ssl_disabled",
}
_INTEGERS = {"connect_timeout", "read_timeout"}
_FLAGS = {"ssl_verify_cert", "ssl_verify_identity", "ssl_disabled"}


def url_from_env(name: str | None = None) -> str:
    """The connection URL for a MySQL or MariaDB source, from the environment variable `name` (default URL_ENV)."""
    var = name or URL_ENV
    url = (os.environ.get(var) or "").strip()
    if not url:
        raise ValueError(f"no MySQL URL in {var}: set it to a URL such as "
                         f"mysql://user:password@host:3306/dbname")
    return url


def _flag(key: str, value: str) -> bool:
    lowered = value.strip().lower()
    if lowered in ("1", "true", "yes", "on"):
        return True
    if lowered in ("0", "false", "no", "off"):
        return False
    raise ValueError(f"the {key} parameter of the MySQL URL takes true or false")


def params_from_url(url: str) -> dict:
    """PyMySQL connection arguments for a URL such as mysql://user:password@host:3306/dbname?charset=utf8mb4.

    The user, password and database name are percent-decoded. A `password` query parameter is taken as the
    password and wins over one before the `@`, as libpq does for Postgres. Error messages never quote the URL.
    """
    scheme, sep, _ = (url or "").strip().partition("://")
    if not sep or scheme.lower() not in SCHEMES:
        raise ValueError("the MySQL URL must start with mysql:// or mariadb://, such as "
                         "mysql://user:password@host:3306/dbname")
    parts = urlsplit(url.strip())
    args: dict = {}
    if parts.hostname:
        args["host"] = parts.hostname
    if parts.port is not None:  # urlsplit raises ValueError for a port that is not a number
        args["port"] = parts.port
    if parts.username:
        args["user"] = unquote(parts.username)
    if parts.password is not None:
        args["password"] = unquote(parts.password)
    database = unquote(parts.path.lstrip("/"))
    if database:
        args["database"] = database
    # Split the query by hand, as the Postgres scrub does: `%XX` is decoded and `+` stays `+`, so the password
    # the driver gets is exactly the one the scrub looks for.
    for pair in filter(None, parts.query.split("&")):
        key, _, value = pair.partition("=")
        key, value = unquote(key), unquote(value)
        if key.lower() == "password":
            args["password"] = value
        elif key in QUERY_ARGS:
            if key in _INTEGERS:
                if not value.isdigit():
                    raise ValueError(f"the {key} parameter of the MySQL URL takes a whole number of seconds")
                args[QUERY_ARGS[key]] = int(value)
            elif key in _FLAGS:
                args[QUERY_ARGS[key]] = _flag(key, value)
            else:
                args[QUERY_ARGS[key]] = value
        else:
            raise ValueError(f"the MySQL URL has a parameter DataRanger does not use: {key!r} "
                             f"(it takes {', '.join(sorted(QUERY_ARGS))})")
    if "host" not in args and "unix_socket" not in args:
        raise ValueError("the MySQL URL names no host, such as mysql://user:password@host:3306/dbname")
    return args


def _scrub(text: str, params: dict) -> str:
    """Remove the URL's password from a driver message: a driver may echo what it was given."""
    for secret in _secrets_of(str(params.get("url") or "")):
        text = text.replace(secret, "***")
    return text


def connect(params: dict):
    """Open a read-only session with PyMySQL. `params` is `{"url": ...}`, a URL from the environment."""
    try:
        import pymysql as driver
    except ImportError:
        raise SystemExit(INSTALL) from None
    args = params_from_url(params["url"])
    args.setdefault("charset", "utf8mb4")
    args["program_name"] = "dataranger"
    # Before any query, and in every later transaction of the session: a write fails with error 1792.
    args["init_command"] = "SET SESSION TRANSACTION READ ONLY"
    return driver.connect(**args)


def _column_values(values: list):
    """Preserve nullable integer precision before pandas coerces int + None columns to float64."""
    if (
        any(v is None for v in values)
        and any(isinstance(v, int) and not isinstance(v, bool) for v in values)
        and all(v is None or (isinstance(v, int) and not isinstance(v, bool)) for v in values)
    ):
        ints = [v for v in values if v is not None]
        if all(-(2**63) <= v < 2**63 for v in ints):
            return pd.array(values, dtype="Int64")
        if all(0 <= v < 2**64 for v in ints):
            return pd.array(values, dtype="UInt64")
        return pd.Series(values, dtype=object)
    return values


def _frame(conn, query: str) -> pd.DataFrame:
    cur = conn.cursor()
    try:
        cur.execute(query)
        columns = [d[0] for d in cur.description]
        rows = list(cur.fetchall())
    finally:
        cur.close()
    if not rows:
        return pd.DataFrame(columns=columns)
    if len(set(columns)) == len(columns):
        return pd.DataFrame({
            col: _column_values([row[i] for row in rows])
            for i, col in enumerate(columns)
        })
    return pd.DataFrame(rows, columns=columns)


def _first_line(e: Exception) -> str:
    """PyMySQL errors carry (code, message): show the message, as Postgres errors read."""
    args = getattr(e, "args", ())
    text = str(args[1]) if len(args) == 2 and isinstance(args[0], int) else str(e)
    return (text.strip().splitlines() or [type(e).__name__])[0]


def run_queries(queries, params: dict, opener=None) -> tuple:
    """Open a session, run the read-only queries and close it. Server errors come back as one readable line."""
    try:
        conn = (opener or connect)(params)
    except SystemExit:
        raise
    except Exception as e:
        raise ValueError(_scrub(f"could not connect to MySQL: {_first_line(e)}", params)) from None
    try:
        return tuple(_frame(conn, q) for q in queries)
    except Exception as e:
        raise ValueError(_scrub(f"MySQL query failed: {_first_line(e)}", params)) from None
    finally:
        conn.close()


def from_mysql(table: str, ref_table: str, manifest_table: str, mapping, days: int | None = None,
               url: str | None = None, url_env: str | None = None, opener=None):
    """Read facts, reference keys and control totals straight from MySQL or MariaDB, as `from_postgres` does.

    The URL comes from `url`, or from the environment variable `url_env` (default URL_ENV). `days` is pushed
    into the facts and manifest SELECTs by `sql.build_queries`, so nothing is read whole and filtered afterwards.
    """
    queries = sql.build_queries(table, ref_table, manifest_table, mapping, days, dialect="mysql")
    params = {"url": url or url_from_env(url_env)}
    return sql.normalize(*run_queries(queries, params, opener), mapping)


def totals_from_mysql(table: str, date: str = "txn_date", segment: str = "channel",
                      amount: str = "amount", key: str | None = None, min_max: bool = False,
                      distinct: tuple[str, ...] | list[str] = (), days: int | None = None,
                      today: _date | None = None, url: str | None = None,
                      url_env: str | None = None, opener=None) -> pd.DataFrame:
    """Compute control totals from a MySQL or MariaDB table read-only, matching the file source.

    The URL comes from `url`, or from the environment variable `url_env` (default URL_ENV). Only the
    requested columns are selected, `--days` is pushed into the SELECT as a `DATE '...'` literal, column
    names match without regard to case, and driver errors have URL passwords scrubbed.
    """
    from ..totals import control_totals

    rel = sql.backticked(sql.relation(table, "source table", backticks=True))
    since = sql.cutoff(days, today)
    wanted = [(date, "--date"), (segment, "--segment"), (amount, "--amount")] \
        + ([(key, "--key")] if key else []) \
        + [(name, "--distinct") for name in distinct]
    params = {"url": url or url_from_env(url_env)}
    try:
        conn = (opener or connect)(params)
    except SystemExit:
        raise
    except Exception as e:
        raise ValueError(_scrub(f"could not connect to MySQL: {_first_line(e)}", params)) from None
    try:
        columns = _frame(conn, f"select * from {rel} limit 0").columns.tolist()
        col_map = {str(c).lower(): str(c) for c in columns}
        missing = [f"{name!r} ({flag})" for name, flag in wanted if name.lower() not in col_map]
        if missing:
            raise ValueError(
                f"the source table has no column {', '.join(missing)}; columns are: {', '.join(map(str, columns))}"
            )
        selected = list(dict.fromkeys(sql.backticked(name) for name, _ in wanted))
        where = f" where {sql.backticked(date)} >= DATE '{since.isoformat()}'" if since else ""
        frame = _frame(conn, f"select {', '.join(selected)} from {rel}{where}")
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(_scrub(f"MySQL query failed: {_first_line(e)}", params)) from None
    finally:
        conn.close()
    wanted_by_lower = {name.lower(): name for name, _ in wanted}
    rename = {
        c: wanted_by_lower[str(c).lower()]
        for c in frame.columns
        if str(c).lower() in wanted_by_lower and c != wanted_by_lower[str(c).lower()]
    }
    if rename:
        frame = frame.rename(columns=rename)
    con = duckdb.connect()
    try:
        con.register("dataranger_facts", frame)
        return control_totals(con, '"dataranger_facts"', date, segment, amount, key, min_max, distinct)
    finally:
        con.close()
