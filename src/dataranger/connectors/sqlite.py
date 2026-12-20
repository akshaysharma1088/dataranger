"""Read a patrol's own three tables straight from a SQLite file. Read-only: SELECT statements, nothing else.

SQLite ships with Python, so there is nothing to install. The file is opened through a
`file:...?mode=ro` URI, so the connection itself cannot write and the file is byte-identical after a
patrol, whatever the caller's user may do to it elsewhere.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from . import sql


def _read_only_uri(path: str) -> str:
    """A read-only SQLite URI for `path`.

    A space, `#` or `?` in the path ends a URI or starts its query, so each one is escaped: a file in
    "a folder #1" opens like any other, and `mode=ro` is still the last thing in the URI.
    """
    resolved = Path(path).expanduser().resolve()
    if not resolved.is_file():
        raise ValueError(f"no SQLite file at {path}")
    quoted = (resolved.as_posix()
              .replace("%", "%25").replace("?", "%3f").replace("#", "%23").replace(" ", "%20"))
    return f"file:{quoted}?mode=ro"


def from_sqlite(path: str, table: str, ref_table: str, manifest_table: str, mapping,
                days: int | None = None):
    """Read facts, reference keys and control totals straight from a SQLite file, as `from_postgres` does.

    `days` is pushed into the facts and control-totals SELECTs by `sql.build_queries` with the sqlite
    dialect, so nothing is read whole and filtered afterwards.
    """
    queries = sql.build_queries(table, ref_table, manifest_table, mapping, days, dialect="sqlite")
    try:
        connection = sqlite3.connect(_read_only_uri(path), uri=True)
    except sqlite3.Error as e:
        raise ValueError(f"cannot open the SQLite file {path} read-only: {e}") from e
    try:
        facts, refs, manifest = (pd.read_sql_query(query, connection) for query in queries)
    except sqlite3.Error as e:
        raise ValueError(f"cannot read the SQLite file {path}: {e}") from e
    finally:
        connection.close()
    return sql.normalize(facts, refs, manifest, mapping)
