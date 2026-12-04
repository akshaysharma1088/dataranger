"""Tests for `dataranger note` (issue #149)."""
import json
from datetime import datetime

import pandas as pd
import pytest

from dataranger.cli import main


def _write_incidents(report_dir):
    rows = [
        {
            "partition": "2026-11-25",
            "problems": "missing_rows",
            "decision": "escalate",
            "action": "",
            "tier": "",
            "residual": "",
        },
        {
            "partition": "2026-11-26",
            "problems": "duplicate_rows",
            "decision": "auto-fixed",
            "action": "dedupe",
            "tier": "auto",
            "residual": "0.0",
        },
    ]
    path = report_dir / "incidents.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def test_note_appends_resolution_and_leaves_incidents_unchanged(tmp_path):
    incidents_path = _write_incidents(tmp_path)
    before_bytes = incidents_path.read_bytes()

    rc = main([
        "note",
        "--report", str(tmp_path),
        "--partition", "2026-11-25",
        "--checked", "compared with the upstream export, three rows were never sent",
        "--decision", "released",
    ])
    assert rc == 0
    assert incidents_path.read_bytes() == before_bytes

    resolutions_path = tmp_path / "resolutions.jsonl"
    lines = resolutions_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    record = json.loads(lines[0])
    assert record["partition"] == "2026-11-25"
    assert record["decision"] == "released"
    assert record["checked"] == "compared with the upstream export, three rows were never sent"
    parsed_ts = datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00"))
    assert parsed_ts.tzinfo is not None

    rc2 = main([
        "note",
        "--report", str(tmp_path),
        "--partition", "2026-11-25",
        "--checked", "rechecked with finance sign-off",
        "--decision", "kept",
    ])
    assert rc2 == 0
    assert len(resolutions_path.read_text(encoding="utf-8").strip().splitlines()) == 2


def test_note_rejects_unknown_partition(tmp_path):
    _write_incidents(tmp_path)
    with pytest.raises(SystemExit, match="unknown partition"):
        main([
            "note",
            "--report", str(tmp_path),
            "--partition", "2026-11-30",
            "--checked", "checked upstream",
            "--decision", "released",
        ])
    assert not (tmp_path / "resolutions.jsonl").exists()


def test_note_rejects_non_escalated_partition(tmp_path):
    _write_incidents(tmp_path)
    with pytest.raises(SystemExit, match="was not escalated"):
        main([
            "note",
            "--report", str(tmp_path),
            "--partition", "2026-11-26",
            "--checked", "checked upstream",
            "--decision", "fixed-by-hand",
        ])
    assert not (tmp_path / "resolutions.jsonl").exists()