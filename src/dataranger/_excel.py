"""Read one worksheet of an Excel workbook, for `--facts-file` and friends.

Excel does not go through a DuckDB reader function, so a workbook is read here into a frame and
registered on the connection instead. The extra stays optional: the base install does not carry a
spreadsheet parser, and a missing one fails with the command that installs it.
"""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pandas as pd

INSTALL = 'reading .xlsx needs the optional extra: pip install "dataranger[excel]"'


def is_workbook(path: str) -> bool:
    """True for a path a spreadsheet parser has to read (.xlsx)."""
    return Path(path).suffix.lower() == ".xlsx"


def _openpyxl():
    try:
        import openpyxl
    except ImportError:
        raise SystemExit(INSTALL) from None
    return openpyxl


def _column_name(value, index: int) -> str:
    name = "" if value is None else str(value).strip()
    return name or f"column_{index + 1}"


def _unique(names: list[str]) -> list[str]:
    """Excel allows duplicate and empty headers; DuckDB needs distinct column names."""
    seen: dict[str, int] = {}
    out: list[str] = []
    for name in names:
        count = seen.get(name, 0) + 1
        seen[name] = count
        out.append(name if count == 1 else f"{name}_{count}")
    return out


def _first_line(e: Exception) -> str:
    return (str(e).strip().splitlines() or [type(e).__name__])[0]


def read_sheet(path: str, sheet: str | None = None) -> pd.DataFrame:
    """The rows of one worksheet as a frame: the named sheet, or the first one.

    Values come back as the workbook stores them. A date cell becomes a date column rather than a
    number, and a column of dates is converted so DuckDB sees a TIMESTAMP and the `--days` window
    can be pushed into the read. An unknown sheet name fails with the sheets that do exist.
    """
    openpyxl = _openpyxl()
    try:
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except Exception as e:  # a file that is not a workbook, or one openpyxl cannot parse
        raise ValueError(f"could not read {path!r} as a workbook: {_first_line(e)}") from None
    try:
        names = list(book.sheetnames)
        if not names:
            raise ValueError(f"{path!r} has no worksheets")
        if sheet is not None and sheet not in names:
            raise ValueError(f"no sheet named {sheet!r} in {path!r}: sheets are {', '.join(names)}")
        rows = book[sheet if sheet is not None else names[0]].iter_rows(values_only=True)
        header = next(rows, None)
        if header is None:
            raise ValueError(f"{path!r} has no rows")
        frame = pd.DataFrame(list(rows), columns=_unique([_column_name(v, i) for i, v in enumerate(header)]))
    finally:
        book.close()
    return _tidy(frame)


def _tidy(frame: pd.DataFrame) -> pd.DataFrame:
    """Drop the empty rows and columns a spreadsheet leaves behind, and give date columns a date type."""
    frame = frame.dropna(axis=0, how="all").dropna(axis=1, how="all").reset_index(drop=True)
    for name in frame.columns:
        column = frame[name]
        if column.dtype == object:
            values = [v for v in column if v is not None and not (isinstance(v, float) and pd.isna(v))]
            if values and all(isinstance(v, (date, datetime)) for v in values):
                frame[name] = pd.to_datetime(column)
    return frame
