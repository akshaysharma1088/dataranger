"""The direct MySQL and MariaDB source: `patrol --mysql`.

As with `--postgres`, the URL comes from an environment variable, never from a flag, the session is
read-only, and the password is scrubbed from anything this code prints. PyMySQL talks to MySQL and MariaDB
alike, so one source covers both; the tests against real servers run once per server that is configured.
"""

from __future__ import annotations

import importlib.util
import os
import sys
import types
from datetime import date, timedelta

import pandas as pd
import pytest

from dataranger.connectors import mysql as my
from dataranger.connectors import sql
from dataranger.patrol import Mapping

HAVE_DRIVER = bool(importlib.util.find_spec("pymysql"))
needs_driver = pytest.mark.skipif(not HAVE_DRIVER, reason='needs the driver: pip install "dataranger[mysql]"')
SERVERS = [pytest.param(os.environ.get(var), id=name, marks=pytest.mark.skipif(
    not os.environ.get(var), reason=f"set {var} to a reachable database to run this"))
    for name, var in (("mysql", "DATARANGER_MYSQL_TEST_URL"), ("mariadb", "DATARANGER_MARIADB_TEST_URL"))]

MAPPING = Mapping(key="txn_id", reference="customer_id", ref_key="customer_id", date="txn_date",
                  segment="channel", amount="amount", category=None)


class ServerError(Exception):
    """What PyMySQL raises: the arguments are (error code, message)."""


class FakeCursor:
    """A cursor that answers like PyMySQL: `description` plus rows, never a DataFrame."""

    def __init__(self, queries, frame, error=None):
        self.queries = queries
        self.frame = frame
        self.error = error

    def execute(self, query):
        self.queries.append(query)
        if self.error:
            raise self.error

    @property
    def description(self):
        return [(name, None, None, None, None, None, None) for name in self.frame.columns]

    def fetchall(self):
        return tuple(self.frame.itertuples(index=False, name=None))

    def close(self):
        pass


class FakeConnection:
    """A DB-API connection that records the queries and hands out one frame per cursor."""

    def __init__(self, frames, error=None):
        self.frames = list(frames)
        self.error = error
        self.queries = []
        self.closed = False
        self.seen = 0

    def cursor(self):
        frame = self.frames[self.seen]
        self.seen += 1
        return FakeCursor(self.queries, frame, self.error)

    def close(self):
        self.closed = True


def _frames():
    facts = pd.DataFrame(
        {
            "txn_id": [1, 2],
            "customer_id": [10, 11],
            "txn_date": [date(2026, 12, 1), date(2026, 12, 2)],
            "channel": ["web", "app"],
            "amount": [5.0, 6.0],
        }
    )
    refs = pd.DataFrame({"customer_id": [10, 11]})
    manifest = pd.DataFrame({"txn_date": [date(2026, 12, 1)], "channel": ["*"], "n": [2], "amount": [11.0]})
    return facts, refs, manifest


def _refused_with(message):
    def refused(params):
        raise ServerError(2003, message)

    return refused


def test_the_url_comes_from_the_environment_and_days_reaches_the_query(monkeypatch):
    monkeypatch.setenv(my.URL_ENV, "mysql://ranger:secret@db.internal:3306/shop")
    seen, opened = {}, []

    def opener(params):
        seen.update(params)
        conn = FakeConnection(_frames())
        opened.append(conn)
        return conn

    facts, refs, manifest = my.from_mysql("transactions", "customers", "control_totals", MAPPING, days=7,
                                          opener=opener)
    assert seen["url"] == "mysql://ranger:secret@db.internal:3306/shop"
    assert len(opened) == 1 and opened[0].closed
    queries = opened[0].queries
    assert all(q.startswith("select ") for q in queries), queries
    since = sql.cutoff(7).isoformat()
    assert queries[0].endswith(f"from `transactions` where `txn_date` >= DATE '{since}'"), queries[0]
    assert queries[1] == "select distinct `customer_id` from `customers`"
    assert queries[2] == f"select * from `control_totals` where `txn_date` >= DATE '{since}'"
    assert list(facts.columns) == ["txn_id", "customer_id", "txn_date", "channel", "amount"]


def test_a_named_variable_is_read_instead_of_the_default(monkeypatch):
    monkeypatch.delenv(my.URL_ENV, raising=False)
    monkeypatch.setenv("PATROL_MYSQL", "mariadb://ranger:secret@db.internal/shop")
    seen = {}

    def opener(params):
        seen.update(params)
        return FakeConnection(_frames())

    my.from_mysql("transactions", "customers", "control_totals", MAPPING, url_env="PATROL_MYSQL", opener=opener)
    assert seen["url"].endswith("/shop")


def test_without_days_nothing_is_filtered_in_the_query():
    facts_q, refs_q, totals_q = sql.build_queries("t", "r", "m", MAPPING, dialect="mysql")
    assert "where" not in facts_q and "where" not in totals_q


def test_a_missing_url_names_the_variable(monkeypatch):
    monkeypatch.delenv(my.URL_ENV, raising=False)
    with pytest.raises(ValueError, match=my.URL_ENV):
        my.from_mysql("transactions", "customers", "control_totals", MAPPING)


def test_every_name_is_backticked_so_qualified_and_reserved_names_work():
    """MySQL reads "double quotes" as a string, so a "quoted" part is rewritten with backticks."""
    mapping = Mapping(key="key", reference="customer_id", ref_key="id", date="order", segment="channel",
                      amount="amount", category="category")
    facts_q, refs_q, totals_q = sql.build_queries('shop."Daily Txns"', "shop.`customers`", "ops.totals", mapping,
                                                  days=3, today=date(2026, 12, 19), dialect="mysql")
    assert facts_q == ("select `key`, `customer_id`, `order`, `channel`, `amount`, `category` "
                       "from `shop`.`Daily Txns` where `order` >= DATE '2026-12-17'")
    assert refs_q == "select distinct `id` from `shop`.`customers`"
    assert totals_q == "select * from `ops`.`totals` where `order` >= DATE '2026-12-17'"


def test_a_backtick_inside_a_quoted_name_is_escaped():
    facts_q, _, _ = sql.build_queries('"odd`name"', "r", "m", MAPPING, dialect="mysql")
    assert "from `odd``name`" in facts_q


@pytest.mark.parametrize("name", ["shop.txns; drop table t", "`a`b`", "shop..txns", "a`b"])
def test_an_unsafe_table_name_is_refused(name):
    with pytest.raises(ValueError, match="fact table name"):
        sql.build_queries(name, "r", "m", MAPPING, dialect="mysql")


def test_the_other_dialects_are_unchanged():
    facts_q, _, totals_q = sql.build_queries("t", "r", "m", MAPPING, days=1, today=date(2026, 12, 19))
    assert facts_q == "select txn_id, customer_id, txn_date, channel, amount from t where txn_date >= '2026-12-19'::date"
    facts_q, _, _ = sql.build_queries("t", "r", "m", MAPPING, days=1, today=date(2026, 12, 19), dialect="bigquery")
    assert facts_q.endswith("where txn_date >= '2026-12-19'")


def test_the_url_becomes_driver_arguments():
    args = my.params_from_url("mysql://ran%40ger:p%40ss@db.internal:3307/my%20shop"
                              "?charset=latin1&connect_timeout=5&ssl_ca=/etc/ca.pem&ssl_verify_cert=true")
    assert args == {"host": "db.internal", "port": 3307, "user": "ran@ger", "password": "p@ss",
                    "database": "my shop", "charset": "latin1", "connect_timeout": 5, "ssl_ca": "/etc/ca.pem",
                    "ssl_verify_cert": True}


def test_a_query_parameter_password_wins_and_keeps_its_plus():
    args = my.params_from_url("mariadb://ranger:inuserinfo@db.internal/shop?password=p%40ss%2Bw0rd+x")
    assert args["password"] == "p@ss+w0rd+x"


@pytest.mark.parametrize("url, message", [
    ("postgresql://ranger:secret@db.internal/shop", "must start with mysql:// or mariadb://"),
    ("db.internal:3306/shop", "must start with mysql:// or mariadb://"),
    ("mysql:///shop", "names no host"),
    ("mysql://ranger:secret@db.internal/shop?sslmode=require", "'sslmode'"),
    ("mysql://ranger:secret@db.internal/shop?connect_timeout=soon", "whole number"),
    ("mysql://ranger:secret@db.internal/shop?ssl_disabled=maybe", "true or false"),
])
def test_a_url_it_cannot_use_says_why_without_quoting_the_password(url, message):
    with pytest.raises(ValueError, match=message) as err:
        my.params_from_url(url)
    assert "secret" not in str(err.value)


def test_a_unix_socket_needs_no_host():
    assert my.params_from_url("mysql://ranger@/shop?unix_socket=/run/mysqld/mysqld.sock") == {
        "user": "ranger", "database": "shop", "unix_socket": "/run/mysqld/mysqld.sock"}


def test_the_session_is_read_only_and_named(monkeypatch):
    got = {}
    fake = types.SimpleNamespace(connect=lambda **kwargs: got.update(kwargs) or "conn")
    monkeypatch.setitem(sys.modules, "pymysql", fake)
    assert my.connect({"url": "mysql://ranger:secret@db.internal/shop"}) == "conn"
    assert got["init_command"] == "SET SESSION TRANSACTION READ ONLY"
    assert got["program_name"] == "dataranger"
    assert got["charset"] == "utf8mb4"
    assert (got["host"], got["user"], got["password"], got["database"]) == ("db.internal", "ranger", "secret", "shop")


def test_without_a_driver_it_says_what_to_install(monkeypatch):
    monkeypatch.setitem(sys.modules, "pymysql", None)
    with pytest.raises(SystemExit, match=r'pip install "dataranger\[mysql\]"'):
        my.run_queries(["select 1"], {"url": "mysql://ranger:secret@db.internal/shop"})


def test_a_missing_table_is_one_line_like_postgres():
    error = ServerError(1146, "Table 'shop.nope' doesn't exist")
    with pytest.raises(ValueError, match=r"^MySQL query failed: Table 'shop.nope' doesn't exist$"):
        my.run_queries(["select 1"], {"url": "mysql://ranger:secret@db.internal/shop"},
                       opener=lambda params: FakeConnection(_frames(), error))


def test_a_missing_column_is_one_line_like_postgres():
    error = ServerError(1054, "Unknown column 'amount' in 'field list'")
    conn = FakeConnection(_frames(), error)
    with pytest.raises(ValueError, match=r"^MySQL query failed: Unknown column 'amount' in 'field list'$"):
        my.run_queries(["select 1"], {"url": "mysql://ranger:secret@db.internal/shop"}, opener=lambda params: conn)
    assert conn.closed


def test_the_password_never_appears_in_a_connection_error():
    url = "mysql://ranger:sup3rs3cret@db.internal:3306/shop"
    with pytest.raises(ValueError) as err:
        my.run_queries(["select 1"], {"url": url}, opener=_refused_with(f"Can't connect using {url}\nmore text"))
    text = str(err.value)
    assert "sup3rs3cret" not in text
    assert text == "could not connect to MySQL: Can't connect using mysql://ranger:***@db.internal:3306/shop"


def test_the_password_is_scrubbed_in_its_decoded_form_too():
    url = "mysql://ranger:p%40ssw0rd@db.internal/shop"
    with pytest.raises(ValueError) as err:
        my.run_queries(["select 1"], {"url": url},
                       opener=_refused_with("Access denied with password p@ssw0rd (url p%40ssw0rd)"))
    text = str(err.value)
    assert "p@ssw0rd" not in text and "p%40ssw0rd" not in text
    assert "***" in text, "nothing was scrubbed"


def test_a_password_given_as_a_url_query_parameter_is_scrubbed():
    url = "mysql://ranger@db.internal:3306/shop?connect_timeout=5&password=p%40ss%2Bw0rd+x"
    with pytest.raises(ValueError) as err:
        my.run_queries(["select 1"], {"url": url},
                       opener=_refused_with("Access denied with password p@ss+w0rd+x (url p%40ss%2Bw0rd+x)"))
    text = str(err.value)
    assert "p@ss+w0rd+x" not in text and "p%40ss%2Bw0rd+x" not in text
    assert "***" in text, "nothing was scrubbed"


def test_the_password_is_scrubbed_from_a_query_error():
    url = "mysql://ranger:sup3rs3cret@db.internal/shop"
    error = ServerError(1064, "You have an error near 'sup3rs3cret'")
    with pytest.raises(ValueError) as err:
        my.run_queries(["select 1"], {"url": url}, opener=lambda params: FakeConnection(_frames(), error))
    assert "sup3rs3cret" not in str(err.value)


@needs_driver
def test_the_password_never_appears_with_a_real_bad_url():
    url = "mysql://ranger:sup3rs3cret@127.0.0.1:1/shop?connect_timeout=2"
    with pytest.raises(ValueError, match="could not connect to MySQL") as err:
        my.run_queries(["select 1"], {"url": url})
    assert "sup3rs3cret" not in str(err.value)


def test_the_cli_names_the_missing_variable(monkeypatch, tmp_path):
    monkeypatch.delenv(my.URL_ENV, raising=False)
    from dataranger.cli import main

    with pytest.raises(SystemExit, match=my.URL_ENV):
        main(["patrol", "--mysql", "--table", "t", "--ref-table", "r", "--manifest-table", "m",
              "--out", str(tmp_path / "out")])


def test_the_cli_reads_a_named_variable(monkeypatch, tmp_path):
    monkeypatch.delenv(my.URL_ENV, raising=False)
    from dataranger.cli import main

    with pytest.raises(SystemExit, match="no MySQL URL in PATROL_MYSQL"):
        main(["patrol", "--mysql", "PATROL_MYSQL", "--table", "t", "--ref-table", "r", "--manifest-table", "m",
              "--out", str(tmp_path / "out")])


def test_the_cli_refuses_two_sources(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(my.URL_ENV, "mysql://ranger:secret@db.internal:3306/shop")
    from dataranger.cli import main

    with pytest.raises(SystemExit) as err:
        main(["patrol", "--mysql", "--postgres", "--table", "t", "--ref-table", "r", "--manifest-table", "m",
              "--out", str(tmp_path / "out")])
    assert err.value.code == 2
    assert "use one source" in capsys.readouterr().err


def test_the_cli_wants_all_three_tables(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv(my.URL_ENV, "mysql://ranger:secret@db.internal:3306/shop")
    from dataranger.cli import main

    with pytest.raises(SystemExit) as err:
        main(["patrol", "--mysql", "--table", "t", "--out", str(tmp_path / "out")])
    assert err.value.code == 2
    assert "missing --ref-table, --manifest-table for the --mysql source" in capsys.readouterr().err


# --- against a real server -------------------------------------------------------------------------------------


def _sql_type(name, series):
    if name == "amount" and series.dtype.kind == "f":
        return "decimal(18,2)"  # what a warehouse keeps money in: it comes back as Decimal
    if series.dtype.kind in "iu":
        return "bigint"
    if series.dtype.kind == "f":
        return "double"
    if len(series) and isinstance(series.iloc[0], date):
        return "date"
    return "varchar(64)"


def _load(url, tables):
    """Create and fill tables with a writable connection (the source's own connection is read-only)."""
    import pymysql

    conn = pymysql.connect(**my.params_from_url(url), autocommit=True)
    try:
        cur = conn.cursor()
        for name, frame in tables.items():
            cur.execute(f"drop table if exists `{name}`")
            cols = ", ".join(f"`{c}` {_sql_type(c, frame[c])}" for c in frame.columns)
            cur.execute(f"create table `{name}` ({cols})")
            marks = ", ".join(["%s"] * len(frame.columns))
            rows = [tuple(None if pd.isna(v) else v.item() if hasattr(v, "item") else v for v in row)
                    for row in frame.itertuples(index=False, name=None)]
            cur.executemany(f"insert into `{name}` values ({marks})", rows)
    finally:
        conn.close()


@needs_driver
@pytest.mark.parametrize("url", SERVERS)
def test_a_write_is_refused_on_this_path(url):
    """The session is read-only before any statement runs, so a write cannot land even for root."""
    _load(url, {"mysql_source_write_probe": pd.DataFrame({"i": [1]})})
    with pytest.raises(ValueError, match="READ ONLY transaction"):
        my.run_queries(["insert into mysql_source_write_probe values (2)"], {"url": url})
    facts, = my.run_queries(["select count(*) as n from mysql_source_write_probe"], {"url": url})
    assert int(facts["n"][0]) == 1


@needs_driver
@pytest.mark.parametrize("url", SERVERS)
def test_a_patrol_from_mysql_matches_the_same_data_from_duckdb(url, tmp_path):
    """The issue's acceptance test: the same planted problems give the same report as --db."""
    duckdb = pytest.importorskip("duckdb")
    from dataranger.bench import generate, inject
    from dataranger.patrol import from_duckdb, patrol

    case = inject(generate(7, "small", start=date.today() - timedelta(days=39), n_days=40))
    tables = {"dr_facts": case.warehouse["transactions"], "dr_customers": case.warehouse["customers"],
              "dr_totals": case.manifest}
    _load(url, tables)
    db = tmp_path / "same.duckdb"
    con = duckdb.connect(str(db))
    for name, frame in tables.items():
        con.register("frame", frame)
        con.execute(f"create table {name} as select * from frame")
        con.unregister("frame")
    con.close()

    mapping = Mapping(category="category")
    for days in (None, 10):
        got = my.from_mysql("dr_facts", "dr_customers", "dr_totals", mapping, days=days, url=url)
        want = from_duckdb(str(db), "dr_facts", "dr_customers", "dr_totals", days, mapping.date)
        want_facts, want_totals = sql.filter_days(want[0], want[2], mapping, days)
        assert len(got[0]) == len(want_facts) and len(got[2]) == len(want_totals)
        a, b = patrol(*got, mapping), patrol(want_facts, want[1], want_totals, mapping)
        assert a.incidents, "the planted problems were not found"
        seen = lambda result: sorted((str(r.get("partition")), tuple(r.get("detectors") or []), r["decision"])
                                     for r in result.incidents)
        assert seen(a) == seen(b)


@needs_driver
@pytest.mark.parametrize("url", SERVERS)
def test_the_cli_patrols_a_real_server(url, monkeypatch, tmp_path):
    from dataranger.cli import main

    facts, refs, manifest = _frames()
    _load(url, {"cli_facts": facts, "cli_customers": refs, "cli_totals": manifest})
    monkeypatch.setenv(my.URL_ENV, url)
    out = tmp_path / "report"
    assert main(["patrol", "--mysql", "--table", "cli_facts", "--ref-table", "cli_customers",
                 "--manifest-table", "cli_totals", "--out", str(out), "--quiet"]) == 0
    assert (out / "dashboard.html").exists() and (out / "audit.jsonl").exists()


def test_totals_from_mysql_matches_file_source_and_patrol_accepts_it(tmp_path, monkeypatch):
    from dataranger.bench import generate, inject
    from dataranger.cli import main

    case = inject(generate(31, "small", n_days=40))
    raw = case.source["transactions"]
    raw_csv = tmp_path / "raw.csv"
    facts_csv = tmp_path / "facts.csv"
    refs_csv = tmp_path / "refs.csv"
    raw.to_csv(raw_csv, index=False)
    case.warehouse["transactions"].to_csv(facts_csv, index=False)
    case.warehouse["customers"].to_csv(refs_csv, index=False)

    monkeypatch.setenv(my.URL_ENV, "mysql://ranger:s3cr3t@db.internal:3306/shop")
    opened = []

    def fake_connect(params):
        conn = FakeConnection([raw.head(0), raw])
        opened.append((params, conn))
        return conn

    monkeypatch.setattr(my, "connect", fake_connect)
    out_mysql = tmp_path / "totals_mysql.csv"
    out_file = tmp_path / "totals_file.csv"
    assert main(["totals", "--mysql", "--table", "raw_transactions", "--out", str(out_mysql)]) == 0
    assert main(["totals", "--facts-file", str(raw_csv), "--out", str(out_file)]) == 0
    assert len(opened) == 1 and opened[0][1].closed
    assert all(q.startswith("select ") for q in opened[0][1].queries)
    pd.testing.assert_frame_equal(pd.read_csv(out_mysql), pd.read_csv(out_file), check_dtype=False)

    assert main(["patrol", "--facts-file", str(facts_csv), "--ref-file", str(refs_csv),
                 "--manifest-file", str(out_mysql), "--skip-metadata-check",
                 "--out", str(tmp_path / "rep")]) == 0
    assert (tmp_path / "rep" / "dashboard.html").exists()


def test_totals_from_mysql_supports_extras_days_case_insensitive_and_scrubs_secrets(tmp_path, monkeypatch):
    from dataranger.cli import main

    raw = pd.DataFrame({
        "TXN_ID": ["T1", "T2"],
        "CUSTOMER_ID": ["C1", "C2"],
        "TXN_DATE": [date.today(), date.today()],
        "CHANNEL": ["card", "wire"],
        "AMOUNT": [12.5, 25.0],
    })
    raw_csv = tmp_path / "raw.csv"
    raw.rename(columns=str.lower).to_csv(raw_csv, index=False)

    monkeypatch.setenv("CUSTOM_MYSQL_URL", "mysql://ranger:p%40ssword@db.internal:3306/shop")
    opened = []

    def fake_connect(params):
        conn = FakeConnection([raw.head(0), raw])
        opened.append((params, conn))
        return conn

    monkeypatch.setattr(my, "connect", fake_connect)
    out_mysql = tmp_path / "totals_mysql.csv"
    out_file = tmp_path / "totals_file.csv"
    common = ["--key", "txn_id", "--extras", "hash_total,min_max", "--distinct", "customer_id"]
    assert main(["totals", "--mysql", "CUSTOM_MYSQL_URL", "--table", "shop.raw_transactions",
                 "--days", "7", *common, "--out", str(out_mysql)]) == 0
    assert main(["totals", "--facts-file", str(raw_csv), *common, "--out", str(out_file)]) == 0
    since = sql.cutoff(7).isoformat()
    assert opened[0][1].queries[1].endswith(f"from `shop`.`raw_transactions` where `txn_date` >= DATE '{since}'")
    pd.testing.assert_frame_equal(pd.read_csv(out_mysql), pd.read_csv(out_file), check_dtype=False)

    def broken(params):
        raise ServerError(1045, "Access denied for p@ssword and p%40ssword")

    monkeypatch.setattr(my, "connect", broken)
    with pytest.raises(SystemExit) as exc:
        main(["totals", "--mysql", "CUSTOM_MYSQL_URL", "--table", "raw_transactions", "--out", str(tmp_path / "x.csv")])
    msg = str(exc.value)
    assert "p@ssword" not in msg and "p%40ssword" not in msg and "***" in msg


def test_totals_from_mysql_rejects_bad_arguments(tmp_path, monkeypatch):
    from dataranger.cli import main

    with pytest.raises(SystemExit) as exc:
        main(["totals", "--mysql", "--out", str(tmp_path / "t.csv")])
    assert exc.value.code == 2
    with pytest.raises(SystemExit) as exc:
        main(["totals", "--mysql", "--table", "raw_transactions", "--out-table", "out_totals"])
    assert exc.value.code == 2
    monkeypatch.delenv(my.URL_ENV, raising=False)
    with pytest.raises(SystemExit) as exc:
        main(["totals", "--mysql", "--table", "raw_transactions", "--out", str(tmp_path / "t.csv")])
    assert my.URL_ENV in str(exc.value)

    monkeypatch.setenv(my.URL_ENV, "mysql://ranger:secret@db.internal:3306/shop")
    monkeypatch.setattr(my, "connect", lambda params: FakeConnection([pd.DataFrame(columns=["txn_date", "channel"])]))
    with pytest.raises(SystemExit) as exc:
        main(["totals", "--mysql", "--table", "raw_transactions", "--out", str(tmp_path / "t.csv")])
    assert "no column 'amount' (--amount)" in str(exc.value)


def test_totals_from_mysql_matches_file_with_decimal_amounts(tmp_path, monkeypatch):
    from decimal import Decimal

    from dataranger.cli import main

    raw_dec = pd.DataFrame({
        "txn_id": ["T1", "T2", "T3"],
        "customer_id": ["C1", "C2", "C1"],
        "txn_date": [date(2026, 12, 1), date(2026, 12, 1), date(2026, 12, 2)],
        "channel": ["card", "wire", "card"],
        "amount": [Decimal("12.50"), Decimal("25.00"), Decimal("7.25")],
    })
    raw_csv = tmp_path / "raw_dec.csv"
    raw_dec.assign(amount=raw_dec["amount"].astype(float)).to_csv(raw_csv, index=False)

    monkeypatch.setenv(my.URL_ENV, "mysql://ranger:secret@db.internal:3306/shop")
    monkeypatch.setattr(my, "connect", lambda params: FakeConnection([raw_dec.head(0), raw_dec]))
    out_mysql = tmp_path / "totals_mysql_dec.csv"
    out_file = tmp_path / "totals_file_dec.csv"
    common = ["--key", "txn_id", "--extras", "hash_total,min_max", "--distinct", "customer_id"]
    assert main(["totals", "--mysql", "--table", "raw_transactions", *common, "--out", str(out_mysql)]) == 0
    assert main(["totals", "--facts-file", str(raw_csv), *common, "--out", str(out_file)]) == 0
    pd.testing.assert_frame_equal(pd.read_csv(out_mysql), pd.read_csv(out_file), check_dtype=False)


@needs_driver
@pytest.mark.parametrize("url", SERVERS)
def test_totals_from_mysql_on_a_real_server_decimal_matches_file(url, tmp_path, monkeypatch):
    from dataranger.cli import main

    raw = pd.DataFrame({
        "txn_id": ["T1", "T2", "T3"],
        "customer_id": ["C1", "C2", "C1"],
        "txn_date": [date(2026, 12, 1), date(2026, 12, 1), date(2026, 12, 2)],
        "channel": ["card", "wire", "card"],
        "amount": [12.50, 25.00, 7.25],
    })
    # _load maps float `amount` to decimal(18,2), so PyMySQL returns Decimal objects.
    _load(url, {"cli_raw_totals": raw})
    raw_csv = tmp_path / "raw.csv"
    raw.to_csv(raw_csv, index=False)

    monkeypatch.setenv(my.URL_ENV, url)
    out_mysql = tmp_path / "totals_mysql.csv"
    out_file = tmp_path / "totals_file.csv"
    common = ["--key", "txn_id", "--extras", "hash_total,min_max", "--distinct", "customer_id"]
    assert main(["totals", "--mysql", "--table", "cli_raw_totals", *common, "--out", str(out_mysql)]) == 0
    assert main(["totals", "--facts-file", str(raw_csv), *common, "--out", str(out_file)]) == 0
    pd.testing.assert_frame_equal(pd.read_csv(out_mysql), pd.read_csv(out_file), check_dtype=False)


def test_totals_from_mysql_preserves_nullable_bigint_distinct_count(tmp_path, monkeypatch):
    from dataranger.cli import main

    raw = pd.DataFrame({
        "txn_date": [date(2026, 12, 25)] * 3,
        "channel": ["card"] * 3,
        "amount": [1, 1, 1],
        "customer_id": pd.Series([2**53, 2**53 + 1, None], dtype=object),
    })
    raw_csv = tmp_path / "raw_bigint.csv"
    raw.to_csv(raw_csv, index=False)

    monkeypatch.setenv(my.URL_ENV, "mysql://ranger:secret@db.internal:3306/shop")
    monkeypatch.setattr(my, "connect", lambda params: FakeConnection([raw.head(0), raw]))
    out_mysql = tmp_path / "totals_mysql_bigint.csv"
    out_file = tmp_path / "totals_file_bigint.csv"
    common = ["--distinct", "customer_id"]
    assert main(["totals", "--mysql", "--table", "raw_transactions", *common, "--out", str(out_mysql)]) == 0
    assert main(["totals", "--facts-file", str(raw_csv), *common, "--out", str(out_file)]) == 0
    got = pd.read_csv(out_mysql)
    want = pd.read_csv(out_file)
    assert int(got.loc[got["channel"] == "*", "distinct_customer_id"].iloc[0]) == 2
    assert int(want.loc[want["channel"] == "*", "distinct_customer_id"].iloc[0]) == 2
    pd.testing.assert_frame_equal(got, want, check_dtype=False)
