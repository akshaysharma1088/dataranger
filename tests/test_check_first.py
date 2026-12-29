"""Check-first ordering for incidents sent to a person (#313).

Synthetic data only.
"""
from __future__ import annotations

import csv
import io
import json
import math
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from dataranger.cli import print_summary
from dataranger.patrol import write_outputs
from dataranger.report import render
from dataranger.summary import check_first_line, check_first_order, markdown


def _inc(partition: str | None, decision: str = "escalate", residual=None, *,
         table_level: bool = False, detectors=None, has_chosen: bool = True) -> dict:
    chosen = {"action": "none", "fix": "none()", "tier": "auto", "residual": residual} if has_chosen else None
    return {
        "partition": partition,
        "table_level": table_level,
        "detectors": detectors or (["schema_contract"] if table_level else ["reconcile_gap"]),
        "decision": decision,
        "chosen": chosen,
        "candidates": [chosen] if chosen else [],
    }


def _res(incidents: list[dict]) -> SimpleNamespace:
    days = sorted({r["partition"] for r in incidents if r.get("partition")})
    return SimpleNamespace(incidents=incidents, days=days, rows=100, lam=0.0135, fixed_table=None)


def test_ranks_largest_residual_first_and_leaves_non_escalated_empty(tmp_path, capsys):
    incidents = [
        _inc("2026-10-19", decision="auto-fixed", residual=0.001),
        _inc("2026-10-20", residual=0.477),
        _inc("2026-10-21", decision="no action needed", residual=0.005),
        _inc("2026-10-22", residual=0.12),
        _inc("2026-10-23", residual=0.81),
    ]
    res = _res(incidents)

    assert check_first_order(incidents) == {4: 1, 1: 2, 3: 3}
    assert check_first_line(incidents) == "Check first: 2026-10-23, 81.0% off the source as loaded"

    write_outputs(res, tmp_path)
    audit = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [r.get("check_first") for r in audit] == [None, 2, None, 3, 1]

    with open(tmp_path / "incidents.csv", encoding="utf-8", newline="") as f:
        header, *rows = csv.reader(f)
    assert header == ["partition", "problems", "decision", "action", "tier", "residual", "check_first"]
    assert [r[header.index("check_first")] for r in rows] == ["", "2", "", "3", "1"]

    md = markdown(res, "orders")
    assert "Check first: 2026-10-23, 81.0% off the source as loaded" in md.splitlines()
    table_days = [line.split("|")[1].strip() for line in md.splitlines() if line.startswith("| 2026-")]
    assert table_days == ["2026-10-23", "2026-10-20", "2026-10-22"]

    print_summary(res, tmp_path, json_output=False)
    assert "Check first: 2026-10-23, 81.0% off the source as loaded" in capsys.readouterr().out.splitlines()

    print_summary(res, tmp_path, json_output=True)
    payload = json.loads(capsys.readouterr().out)
    assert payload["check_first"] == [
        {"rank": 1, "partition": "2026-10-23", "residual": 0.81},
        {"rank": 2, "partition": "2026-10-20", "residual": 0.477},
        {"rank": 3, "partition": "2026-10-22", "residual": 0.12},
    ]


def test_ties_break_oldest_date_first():
    incidents = [
        _inc("2026-10-25", residual=0.477),
        _inc("2026-10-20", residual=0.477),
        _inc("2026-10-22", residual=0.477),
    ]
    assert check_first_order(incidents) == {1: 1, 2: 2, 0: 3}
    assert check_first_line(incidents) == "Check first: 2026-10-20, 47.7% off the source as loaded"


def test_ranks_scale_shift_day_by_as_loaded_gap_and_falls_back_to_chosen(tmp_path, capsys):
    scale_shift = {
        "partition": "2026-10-20",
        "table_level": False,
        "detectors": ["scale_shift", "reconcile_gap"],
        "decision": "escalate",
        "chosen": {"action": "rescale", "fix": "rescale(channel=web, factor=0.01)", "tier": "auto", "residual": 0.035},
        "candidates": [
            {"action": "none", "fix": "none()", "tier": "auto", "residual": 97.076},
            {"action": "rescale", "fix": "rescale(channel=web, factor=0.01)", "tier": "auto", "residual": 0.035},
        ],
    }
    small_gap = _inc("2026-10-21", residual=0.12)
    fallback_day = {
        "partition": "2026-10-22",
        "table_level": False,
        "detectors": ["duplicate_keys", "reconcile_gap"],
        "decision": "escalate",
        "chosen": {"action": "dedupe", "fix": "dedupe()", "tier": "auto", "residual": 0.035},
        "candidates": [
            {"action": "none", "fix": "none()", "tier": "auto", "residual": math.inf},
            {"action": "dedupe", "fix": "dedupe()", "tier": "auto", "residual": 0.035},
        ],
    }

    res = _res([small_gap, scale_shift, fallback_day])
    assert check_first_order(res.incidents) == {1: 1, 0: 2, 2: 3}
    assert check_first_line(res.incidents) == "Check first: 2026-10-20, 9,707.6% off the source as loaded"
    assert check_first_line([fallback_day]) == "Check first: 2026-10-22, 3.5% off the source after best-supported fix"

    print_summary(res, tmp_path, json_output=True)
    payload = json.loads(capsys.readouterr().out)
    assert payload["check_first"] == [
        {"rank": 1, "partition": "2026-10-20", "residual": 97.076},
        {"rank": 2, "partition": "2026-10-21", "residual": 0.12},
        {"rank": 3, "partition": "2026-10-22", "residual": 0.035},
    ]

    if shutil.which("node") is not None:
        html = render([small_gap, scale_shift, fallback_day], title="Patrol", run_date="2026-10-24")
        data, script = html.split('<script type="application/json" id="data">')[1].split("</script><script>")
        harness = """
const el = () => ({value:'', innerHTML:'', dataset:{}, style:{}, setAttribute(){}, getAttribute(){return null},
  addEventListener(){}, querySelectorAll(){return []}, querySelector(){return {}}});
const els = {data: {textContent: %s}};
global.document = {getElementById: id => els[id] = els[id] || el(), querySelectorAll: () => [], documentElement: el()};
global.window = {location: {protocol: 'about:', hash: ''}, addEventListener(){}, localStorage: {}};
""" % json.dumps(data)
        checks = """
const order = Array.from(els.list.innerHTML.matchAll(/data-i="(\\d+)"[\\s\\S]*?<span class="rank"[^>]*>#(\\d+)<\\/span>/g), m => [+m[1], +m[2]]);
console.log(JSON.stringify({sel, order}));
"""
        run = subprocess.run(["node", "-e", harness + script.split("</script>")[0] + checks],
                             capture_output=True, text=True, encoding="utf-8", timeout=60)
        assert run.returncode == 0, run.stderr
        assert json.loads(run.stdout) == {"sel": 1, "order": [[1, 1], [0, 2], [2, 3]]}


@pytest.mark.parametrize("bad_residual", [None, math.inf, math.nan])
def test_unknown_residual_ranks_ahead_of_every_finite_number(tmp_path, capsys, bad_residual):
    incidents = [
        _inc("2026-10-20", residual=0.95),
        _inc("2026-10-21", residual=bad_residual),
        _inc("2026-10-22", has_chosen=False),
    ]
    res = _res(incidents)
    assert check_first_order(incidents) == {1: 1, 2: 2, 0: 3}
    assert check_first_line(incidents) == "Check first: 2026-10-21, gap unknown"

    print_summary(res, tmp_path, json_output=True)
    payload = json.loads(capsys.readouterr().out)
    assert payload["check_first"] == [
        {"rank": 1, "partition": "2026-10-21", "residual": None},
        {"rank": 2, "partition": "2026-10-22", "residual": None},
        {"rank": 3, "partition": "2026-10-20", "residual": 0.95},
    ]


def test_no_escalations_omits_column_summary_line_and_json_key(tmp_path, capsys):
    incidents = [
        _inc("2026-10-20", decision="auto-fixed", residual=0.001),
        _inc("2026-10-21", decision="no action needed", residual=0.005),
    ]
    res = _res(incidents)
    assert check_first_order(incidents) == {}
    assert check_first_line(incidents) is None

    write_outputs(res, tmp_path)
    audit = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all("check_first" not in r for r in audit)

    with open(tmp_path / "incidents.csv", encoding="utf-8", newline="") as f:
        header, *rows = csv.reader(f)
    assert header == ["partition", "problems", "decision", "action", "tier", "residual"]
    assert len(rows) == 2

    md = markdown(res, "orders")
    assert "Check first:" not in md

    print_summary(res, tmp_path, json_output=False)
    assert "Check first:" not in capsys.readouterr().out

    print_summary(res, tmp_path, json_output=True)
    assert "check_first" not in json.loads(capsys.readouterr().out)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_dashboard_sorts_escalated_worst_first_and_shows_rank_badges():
    incidents = [
        _inc("2026-10-20", residual=0.2),
        _inc("2026-10-21", residual=0.477),
        _inc("2026-10-22", residual=math.inf),
        _inc("2026-10-23", decision="auto-fixed", residual=0.001),
    ]
    html = render(incidents, title="Patrol", run_date="2026-10-24")
    data, script = html.split('<script type="application/json" id="data">')[1].split("</script><script>")
    harness = """
const el = () => ({value:'', innerHTML:'', dataset:{}, style:{}, setAttribute(){}, getAttribute(){return null},
  addEventListener(){}, querySelectorAll(){return []}, querySelector(){return {}}});
const els = {data: {textContent: %s}};
global.document = {getElementById: id => els[id] = els[id] || el(), querySelectorAll: () => [], documentElement: el()};
global.window = {location: {protocol: 'about:', hash: ''}, addEventListener(){}, localStorage: {}};
let file; global.Blob = class { constructor(parts) { file = parts.join(''); } };
global.URL = {createObjectURL: () => '', revokeObjectURL(){}};
global.document.createElement = () => ({click(){}});
""" % json.dumps(data)
    checks = """
const order = Array.from(els.list.innerHTML.matchAll(/data-i="(\\d+)"[\\s\\S]*?<span class="rank"[^>]*>#(\\d+)<\\/span>/g), m => [+m[1], +m[2]]);
downloadCsv(inc);
console.log(JSON.stringify({sel, order, detail: els.detail.innerHTML, file}));
"""
    run = subprocess.run(["node", "-e", harness + script.split("</script>")[0] + checks],
                         capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert run.returncode == 0, run.stderr
    out = json.loads(run.stdout)
    assert out["order"] == [[2, 1], [1, 2], [0, 3]]
    assert out["sel"] == 2
    assert "#1</span>" in out["detail"]
    header, *rows = csv.reader(io.StringIO(out["file"], newline=""))
    assert header == ["partition", "problems", "decision", "action", "tier", "residual", "check_first"]
    assert [r[6] for r in rows] == ["3", "2", "1", ""]
