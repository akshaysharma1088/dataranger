"""Read BigQuery directly or through a dbt target. Read-only: three SELECT statements, nothing else.

Needs the BigQuery client: pip install "dataranger[bigquery]"
The jobs are labelled application=dataranger, so they are easy to find in the project's job history.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

INSTALL = 'Reading BigQuery needs the BigQuery client: pip install "dataranger[bigquery]"'
METHODS = ("oauth", "service-account", "service-account-json")


def params_from_profile(output: dict) -> dict:
    """Client settings for a dbt-bigquery output: auth method, billing project, location, key file and the
    profile's maximum_bytes_billed cost cap."""
    method = output.get("method") or "oauth"
    if method not in METHODS:
        raise ValueError(f"dbt BigQuery auth method {method!r} is not supported yet ({', '.join(METHODS)} are)")
    project = output.get("execution_project") or output.get("project") or output.get("database")
    params = {"method": method, "project": project, "location": output.get("location")}
    cap = output.get("maximum_bytes_billed")
    if cap not in (None, ""):
        if isinstance(cap, bool) or not str(cap).isdigit() or int(cap) <= 0:
            raise ValueError(f"dbt BigQuery maximum_bytes_billed must be a positive whole number of bytes, not {cap!r}")
        params["maximum_bytes_billed"] = int(cap)
    if method == "service-account":
        keyfile = output.get("keyfile")
        if not keyfile:
            raise ValueError("dbt BigQuery method service-account needs keyfile in the profile")
        path = Path(keyfile).expanduser()
        if not path.is_absolute():
            path = Path(output.get("_project_dir", ".")) / path
        params["keyfile"] = str(path)
    elif method == "service-account-json":
        if not isinstance(output.get("keyfile_json"), dict):
            raise ValueError("dbt BigQuery method service-account-json needs keyfile_json in the profile")
        params["keyfile_json"] = output["keyfile_json"]
    return {k: v for k, v in params.items() if v not in (None, "")}


def connect(params: dict):
    """A BigQuery client: application default credentials (oauth) or the profile's service account key."""
    try:
        from google.cloud import bigquery
    except ImportError:
        raise SystemExit(INSTALL) from None
    params = dict(params)
    method = params.pop("method", "oauth")
    kwargs = {k: params[k] for k in ("project", "location") if params.get(k)}
    if method == "service-account":
        return bigquery.Client.from_service_account_json(params["keyfile"], **kwargs)
    if method == "service-account-json":
        return bigquery.Client.from_service_account_info(params["keyfile_json"], **kwargs)
    return bigquery.Client(**kwargs)


def _frame(client, query: str, maximum_bytes_billed: int | None = None) -> pd.DataFrame:
    """Run one query. With maximum_bytes_billed, BigQuery refuses (without charging) a query that would scan more."""
    job_config = None
    try:
        from google.cloud import bigquery

        settings = {"labels": {"application": "dataranger"}}
        if maximum_bytes_billed:
            settings["maximum_bytes_billed"] = maximum_bytes_billed
        job_config = bigquery.QueryJobConfig(**settings)
    except ImportError:  # a test's stand-in client
        pass
    rows = client.query(query, job_config=job_config).result()
    # Infer by column. With a NULL, ordinary float inference can round distinct
    # transaction IDs above 2**53 to the same value before a later cast.
    fields = rows.schema
    columns = [[] for _ in fields]
    for row in rows:
        for column, value in zip(columns, row.values(), strict=True):
            column.append(value)
    data = {}
    for i, field in enumerate(fields):
        scalar = getattr(field, "mode", None) != "REPEATED"
        if scalar and getattr(field, "field_type", None) in ("INT64", "INTEGER"):
            data[i] = pd.array(columns[i], dtype="Int64")
        else:
            data[i] = columns[i]
    return pd.DataFrame(data).set_axis([field.name for field in fields], axis=1)


def run_queries(queries, params: dict, opener=None) -> tuple:
    """Run the read-only queries with one client. BigQuery errors come back as one readable line."""
    try:
        client = (opener or connect)(params)
    except SystemExit:
        raise
    except Exception as e:
        raise ValueError(f"could not connect to BigQuery: {_first_line(e)}") from None
    try:
        return tuple(_frame(client, q, params.get("maximum_bytes_billed")) for q in queries)
    except Exception as e:
        raise ValueError(f"BigQuery query failed: {_first_line(e)}") from None
    finally:
        close = getattr(client, "close", None)
        if close:
            close()


def _first_line(e: Exception) -> str:
    return (str(e).strip().splitlines() or [type(e).__name__])[0]


def _table(name: str) -> str:
    """Quote a dataset.table or project.dataset.table, allowing hyphens in project IDs."""
    if not re.fullmatch(r"(?:[A-Za-z0-9_-]+\.)?[A-Za-z0-9_]+\.[A-Za-z0-9_]+", name):
        raise ValueError(f"invalid BigQuery table {name!r}: use dataset.table or project.dataset.table")
    return f"`{name}`"


def from_bigquery(table: str, ref_table: str, manifest_table: str, mapping, days: int | None = None,
                  maximum_bytes_billed: int | None = None) -> tuple:
    """Run a direct patrol with Application Default Credentials and a per-job billing limit."""
    from . import sql

    cap = 10**9 if maximum_bytes_billed is None else maximum_bytes_billed
    if cap <= 0:
        raise ValueError("--maximum-bytes-billed must be a positive number of bytes")
    queries = sql.build_queries(_table(table), _table(ref_table), _table(manifest_table),
                                mapping, days=days, dialect="bigquery")
    frames = run_queries(queries, params={"maximum_bytes_billed": cap})
    return sql.normalize(*frames, mapping)
