"""Direct BigQuery patrols use ADC and cap every job, including the reference read."""
import sys
from datetime import date
from types import ModuleType, SimpleNamespace

import pytest

from dataranger.cli import main
from dataranger.connectors import bigquery as bq
from dataranger.patrol import Mapping

TABLES = ["--table", "my-project.shop.sales", "--ref-table", "shop.customers",
          "--manifest-table", "shop.totals"]


@pytest.fixture
def client(monkeypatch):
    class Rows(list):
        def __init__(self, row):
            super().__init__([row])
            self.schema = [SimpleNamespace(name=k) for k in row]

    class Client:
        def __init__(self):
            self.jobs = []
            self.closed = False

        def query(self, query, job_config):
            self.jobs.append((query, job_config))
            today = date.today()
            row = [dict(txn_id=1, customer_id=2, txn_date=today, channel="web", amount=5, category="a"),
                   dict(customer_id=2), dict(txn_date=today, channel="*", n=1, amount=5)][len(self.jobs) - 1]
            return SimpleNamespace(result=lambda: Rows(row))

        def close(self):
            self.closed = True

    stub = Client()
    cloud = ModuleType("google.cloud")
    cloud.bigquery = SimpleNamespace(Client=lambda: stub, QueryJobConfig=SimpleNamespace)
    monkeypatch.setitem(sys.modules, "google.cloud", cloud)
    return stub


@pytest.mark.parametrize("flags, cap", [([], 10**9), (["--maximum-bytes-billed", "50000000"], 50000000)])
def test_patrol_bigquery(client, tmp_path, flags, cap):
    assert main(["patrol", "--bigquery", *TABLES, "--days", "1", "--out", str(tmp_path), *flags]) == 0
    assert (tmp_path / "dashboard.html").exists()
    assert client.closed and len(client.jobs) == 3
    for query, config in client.jobs:
        assert query.startswith("select ")
        assert config.maximum_bytes_billed == cap
        assert config.labels == {"application": "dataranger"}
    facts, refs, totals = [query for query, _ in client.jobs]
    assert "from `my-project.shop.sales`" in facts
    cutoff = f"where txn_date >= '{date.today().isoformat()}'"
    assert cutoff in facts and cutoff in totals
    assert "where" not in refs


@pytest.mark.parametrize("flags", [["--postgres"], ["--maximum-bytes-billed", "0"],
                                   ["--maximum-bytes-billed", "-5"]])
def test_bad_flags_fail_before_query(client, flags, capsys):
    with pytest.raises(SystemExit):
        main(["patrol", "--bigquery", *TABLES, *flags])
    assert not client.jobs
    assert "unrecognized arguments" not in capsys.readouterr().err


def test_invalid_name_is_rejected_before_open(monkeypatch):
    monkeypatch.setattr(bq, "connect", lambda params: pytest.fail("opened a client"))
    with pytest.raises(ValueError, match="table"):
        bq.from_bigquery("shop.sales; drop table sales", "shop.refs", "shop.man", Mapping())


def test_failed_job_stops_patrol_and_closes_client(client):
    def fail(query, job_config):
        raise RuntimeError("billing cap exceeded")

    client.query = fail
    with pytest.raises(SystemExit, match="billing cap exceeded"):
        main(["patrol", "--bigquery", *TABLES])
    assert client.closed


def test_cap_is_not_silently_ignored_for_another_source(capsys):
    with pytest.raises(SystemExit):
        main(["patrol", "--sqlite", "unused.db", *TABLES, "--maximum-bytes-billed", "100"])
    assert "--maximum-bytes-billed requires --bigquery" in capsys.readouterr().err


@pytest.mark.parametrize("field_type", ["INTEGER", "INT64"])
def test_nullable_ids_keep_integer_precision(client, field_type):
    class Rows(list):
        schema = [SimpleNamespace(name="txn_id", field_type=field_type, mode="NULLABLE"),
                  SimpleNamespace(name="items", field_type=field_type, mode="REPEATED")]

    rows = Rows([dict(txn_id=value, items=[1, 2]) for value in (2**53, 2**53 + 1, None)])
    client.query = lambda query, job_config: SimpleNamespace(result=lambda: rows)

    frame = bq._frame(client, "select txn_id, items from sales")
    assert frame.txn_id.iloc[:2].tolist() == [2**53, 2**53 + 1]
    assert frame.txn_id.isna().tolist() == [False, False, True]
    assert not frame.txn_id.duplicated().any()
    assert frame["items"].tolist() == [[1, 2]] * 3
