"""Reading .xlsx workbooks with `--facts-file`, `--ref-file` and `--manifest-file`.

Excel does not go through a DuckDB reader, so a workbook is read with the optional `excel` extra
(openpyxl) and registered on the connection. These tests build their workbooks in a temporary
folder and skip when the extra is not installed, so the base install still passes its suite.
"""
from __future__ import annotations

import sys

import pandas as pd
import pytest

from dataranger._excel import read_sheet
from dataranger.cli import main
from dataranger.patrol import from_files

openpyxl = pytest.importorskip("openpyxl", reason='needs the optional extra: pip install "dataranger[excel]"')

FACTS = pd.DataFrame({
    "txn_id": [1, 2, 3, 4],
    "customer_id": [1, 2, 1, 2],
    "txn_date": pd.to_datetime(["2026-03-01", "2026-03-01", "2026-03-02", "2026-03-02"]),
    "channel": ["web"] * 4,
    "amount": [10.0, 20.0, 10.0, 20.0],
})
REFS = pd.DataFrame({"customer_id": [1, 2]})
MANIFEST = pd.DataFrame({
    "txn_date": pd.to_datetime(["2026-03-01", "2026-03-02"]),
    "channel": ["*", "*"], "n": [2, 2], "amount": [30.0, 30.0],
})


def _workbook(path, frames, sheets=None):
    """Write one sheet per frame, in order, with the given names."""
    names = sheets or [f"sheet{i + 1}" for i in range(len(frames))]
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, frame in zip(names, frames):
        sheet = book.create_sheet(title=name)
        sheet.append(list(frame.columns))
        for row in frame.itertuples(index=False):
            sheet.append([None if pd.isna(v) else v for v in row])
    book.save(path)
    return path


def _inputs(tmp_path):
    facts = _workbook(tmp_path / "facts.xlsx", [FACTS])
    refs = _workbook(tmp_path / "refs.xlsx", [REFS])
    manifest = _workbook(tmp_path / "manifest.xlsx", [MANIFEST])
    return facts, refs, manifest


def test_a_workbook_reads_as_the_same_rows_as_its_csv(tmp_path):
    facts, refs, manifest = _inputs(tmp_path)
    got = from_files(str(facts), str(refs), str(manifest))
    for name, frame, expected in zip(("facts", "refs", "manifest"), got, (FACTS, REFS, MANIFEST)):
        assert list(frame.columns) == list(expected.columns), name
        assert len(frame) == len(expected), name
        if "amount" in expected:
            assert [float(v) for v in frame["amount"]] == [float(v) for v in expected["amount"]], name


def test_a_patrol_on_a_workbook_matches_the_same_data_from_csv(tmp_path, capsys):
    facts, refs, manifest = _inputs(tmp_path)
    csv_args = ["--facts-file", str(tmp_path / "facts.csv"), "--ref-file", str(tmp_path / "refs.csv"),
                "--manifest-file", str(tmp_path / "manifest.csv")]
    for name, frame in (("facts", FACTS), ("refs", REFS), ("manifest", MANIFEST)):
        frame.to_csv(tmp_path / f"{name}.csv", index=False)
    xlsx_args = ["--facts-file", str(facts), "--ref-file", str(refs), "--manifest-file", str(manifest)]
    out = tmp_path / "report"
    assert main(["patrol", *csv_args, "--out", str(out), "--json"]) == 0
    from_csv = capsys.readouterr().out
    assert main(["patrol", *xlsx_args, "--out", str(tmp_path / "report2"), "--json"]) == 0
    from_xlsx = capsys.readouterr().out
    assert '"incidents"' in from_csv
    assert from_csv.replace(str(out), "") == from_xlsx.replace(str(tmp_path / "report2"), "")


def test_the_days_window_is_pushed_into_a_workbook_read(tmp_path):
    facts, refs, manifest = _inputs(tmp_path)
    got = from_files(str(facts), str(refs), str(manifest), days=1, today=pd.Timestamp("2026-03-02").date())
    assert sorted(got[0]["txn_date"].dt.strftime("%Y-%m-%d").unique()) == ["2026-03-02"]


def test_a_named_sheet_is_read_and_an_unknown_one_lists_the_sheets(tmp_path):
    path = _workbook(tmp_path / "book.xlsx", [REFS, FACTS], sheets=["customers", "payments"])
    assert list(read_sheet(str(path)).columns) == ["customer_id"], "the first sheet by default"
    assert list(read_sheet(str(path), "payments").columns) == list(FACTS.columns)
    with pytest.raises(ValueError, match=r"sheets are customers, payments"):
        read_sheet(str(path), "nope")


def test_the_sheet_option_reaches_every_workbook_input(tmp_path, capsys):
    """One --sheet names the worksheet read from each workbook, so a set of exports with a second
    sheet called `data` patrols without exporting to CSV first."""
    facts = _workbook(tmp_path / "facts.xlsx", [pd.DataFrame({"note": ["x"]}), FACTS], sheets=["cover", "data"])
    refs = _workbook(tmp_path / "refs.xlsx", [pd.DataFrame({"note": ["x"]}), REFS], sheets=["cover", "data"])
    manifest = _workbook(tmp_path / "manifest.xlsx", [pd.DataFrame({"note": ["x"]}), MANIFEST], sheets=["cover", "data"])
    assert main(["patrol", "--facts-file", str(facts), "--sheet", "data", "--ref-file", str(refs),
                 "--manifest-file", str(manifest), "--out", str(tmp_path / "report"), "--quiet"]) == 0
    assert (tmp_path / "report" / "dashboard.html").exists()
    # and a workbook without that sheet says which sheets it does have
    with pytest.raises(SystemExit, match=r"sheets are cover"):
        main(["patrol", "--facts-file", str(facts), "--sheet", "nope", "--ref-file", str(refs),
              "--manifest-file", str(manifest), "--out", str(tmp_path / "report2")])


def test_without_the_extra_the_error_names_the_install_command(tmp_path, monkeypatch):
    path = _workbook(tmp_path / "facts.xlsx", [FACTS])
    monkeypatch.setitem(sys.modules, "openpyxl", None)
    with pytest.raises(SystemExit, match=r'dataranger\[excel\]'):
        read_sheet(str(path))


def test_the_old_xls_format_says_to_save_as_xlsx(tmp_path):
    path = tmp_path / "old.xls"
    path.write_bytes(b"not a real xls")
    with pytest.raises(ValueError, match=r"save it as \.xlsx"):
        from_files(str(path), str(path), str(path))


def test_a_text_amount_is_refused_rather_than_counted_as_zero(tmp_path):
    facts = FACTS.copy()
    facts["amount"] = ["10.00", "20.00", "10.00", "20.00"]  # a spreadsheet column stored as text
    path = _workbook(tmp_path / "facts.xlsx", [facts])
    refs = _workbook(tmp_path / "refs.xlsx", [REFS])
    manifest = _workbook(tmp_path / "manifest.xlsx", [MANIFEST])
    with pytest.raises(SystemExit, match=r"holds text, not numbers"):
        main(["patrol", "--facts-file", str(path), "--ref-file", str(refs), "--manifest-file", str(manifest),
              "--out", str(tmp_path / "report")])


def test_totals_reads_a_workbook(tmp_path, capsys):
    path = _workbook(tmp_path / "facts.xlsx", [FACTS])
    out = tmp_path / "totals.csv"
    assert main(["totals", "--facts-file", str(path), "--out", str(out)]) == 0
    written = pd.read_csv(out)
    assert out.exists() and len(written) == 4, "one row per day and per segment"
    assert sorted(written["amount"].tolist()) == [30.0, 30.0, 30.0, 30.0]


def test_a_sheet_with_no_workbook_behind_it_is_refused(tmp_path):
    """`--sheet` used to be dropped in silence when every input was a CSV."""
    for name, frame in (("facts", FACTS), ("refs", REFS), ("manifest", MANIFEST)):
        frame.to_csv(tmp_path / f"{name}.csv", index=False)
    args = ["--facts-file", str(tmp_path / "facts.csv"), "--ref-file", str(tmp_path / "refs.csv"),
            "--manifest-file", str(tmp_path / "manifest.csv"), "--out", str(tmp_path / "report")]
    with pytest.raises(SystemExit, match=r"--sheet 'data' names a worksheet, but none of"):
        main(["patrol", *args, "--sheet", "data"])
    with pytest.raises(SystemExit, match=r"names a worksheet, but .* is not an .xlsx workbook"):
        main(["totals", "--facts-file", str(tmp_path / "facts.csv"), "--sheet", "data",
              "--out", str(tmp_path / "totals.csv")])
