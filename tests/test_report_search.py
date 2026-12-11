"""The dashboard incident queue has an accessible search box that filters within the selected tab."""
from __future__ import annotations

import json
import shutil
import subprocess

import pytest

from dataranger.cli import main
from dataranger.report import render


def _sample_incidents():
    return [
        {
            "partition": "2026-10-28",
            "decision": "auto-fixed",
            "detectors": ["scale_shift", "reconcile_gap"],
            "table_level": False,
            "context": {
                "alerts": [{"detector": "scale_shift", "channel": "ach"}],
                "channels": {
                    "ach": {"rows": 10, "source_rows": 10, "amount": 5000.0, "source_amount": 50.0},
                    "card": {"rows": 20, "source_rows": 20, "amount": 100.0, "source_amount": 100.0},
                },
            },
            "chosen": {"fix": "rescale(channel=ach, factor=0.01)", "residual": 0.0, "tier": "auto"},
            "candidates": [],
        },
        {
            "partition": "2026-11-23",
            "decision": "escalate",
            "detectors": ["duplicate_keys", "reconcile_gap"],
            "table_level": False,
            "context": {
                "alerts": [{"detector": "duplicate_keys", "extra_rows": 20}],
                "channels": {
                    "ach": {"rows": 10, "source_rows": 10, "amount": 50.0, "source_amount": 50.0},
                    "card": {"rows": 30, "source_rows": 10, "amount": 300.0, "source_amount": 100.0},
                },
            },
            "chosen": None,
            "candidates": [],
        },
        {
            "partition": "2026-11-25",
            "decision": "escalate",
            "detectors": ["mix_rise", "reconcile_gap"],
            "table_level": False,
            "context": {
                "alerts": [{"detector": "mix_rise", "column": "category", "value": "travel"}],
                "channels": {},
            },
            "chosen": None,
            "candidates": [],
        },
    ]


def test_dashboard_has_accessible_search_box_and_print_hide():
    html = render(_sample_incidents(), title="Patrol", run_date="2026-11-26")

    tablist_pos = html.index('role="tablist"')
    search_pos = html.index('id="search"')
    list_pos = html.index('id="list"')
    assert tablist_pos < search_pos < list_pos

    input_tag = html[html.index("<input", tablist_pos):html.index(">", search_pos) + 1]
    assert 'type="search"' in input_tag
    assert 'aria-label="' in input_tag

    print_block = html[html.index("@media print{"):]
    print_block = print_block[:print_block.index("</style>")]
    assert ".search-wrap{display:none}" in print_block
    assert "No incidents match." in html


def test_demo_dashboard_includes_search_field(tmp_path):
    assert main(["demo", "--out", str(tmp_path)]) == 0
    html = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert 'id="search"' in html
    assert 'aria-label="Filter incidents' in html


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_dashboard_search_filters_by_date_segment_problem_and_tab():
    html = render(_sample_incidents(), title="Patrol", run_date="2026-11-26")
    data_json = html.split('<script type="application/json" id="data">')[1].split("</script>")[0]
    js_code = html.split(f'<script type="application/json" id="data">{data_json}</script><script>')[1].split(
        "</script>"
    )[0]

    harness = """
const DATA_TEXT = %s;
function makeEl(id) {
  return {
    id, value: '', innerHTML: '', textContent: '', dataset: {}, classList: { add(){}, remove(){} },
    attrs: {}, listeners: {},
    setAttribute(k, v) { this.attrs[k] = v; },
    addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); },
    querySelectorAll() { return []; },
    querySelector() { return { textContent: '' }; },
    scrollIntoView() {},
  };
}
const els = {
  data: { textContent: DATA_TEXT },
  search: makeEl('search'),
  list: makeEl('list'),
  summary: makeEl('summary'),
  path: makeEl('path'),
  t0: makeEl('t0'),
  t1: makeEl('t1'),
  detail: makeEl('detail'),
  toast: makeEl('toast'),
};
const tabBtns = ['escalate', 'fixed', 'benign', 'open', 'all'].map(t => {
  const b = makeEl('tab-' + t);
  b.dataset = { tab: t };
  return b;
});
global.document = {
  getElementById: id => els[id] || makeEl(id),
  querySelectorAll: sel => sel === '[data-tab]' ? tabBtns : [],
};
global.window = { matchMedia: () => ({ matches: false }) };
%s
function visibleItems() {
  return (els.list.innerHTML.match(/class="item"/g) || []).length;
}
function assert(cond, msg) { if (!cond) throw new Error(msg); }

// Default tab is 'escalate' (2 incidents: 2026-11-23 card, 2026-11-25 travel)
assert(visibleItems() === 2, 'initial escalate count: ' + visibleItems());

// Filter by date within escalate tab
els.search.value = '2026-11-23';
els.search.listeners.input[0]();
assert(visibleItems() === 1, 'date filter count');

// Filter by segment ('ach' is only on 'fixed' tab, so escalate tab shows empty message)
els.search.value = 'ach';
els.search.listeners.input[0]();
assert(visibleItems() === 0, 'ach not in escalate');
assert(els.list.innerHTML.includes('No incidents match.'), 'empty state text');

// Switch to 'fixed' tab: 'ach' now matches 1 incident
tabBtns.find(b => b.dataset.tab === 'fixed').onclick();
assert(visibleItems() === 1, 'ach in fixed tab');

// Switch to 'all' tab and filter by problem name ('duplicate')
tabBtns.find(b => b.dataset.tab === 'all').onclick();
els.search.value = 'duplicate';
els.search.listeners.input[0]();
assert(visibleItems() === 1, 'problem filter in all tab');

// Escape clears the search and restores all 3 incidents in 'all' tab
els.search.listeners.keydown[0]({ key: 'Escape' });
assert(els.search.value === '', 'escape cleared value');
assert(visibleItems() === 3, 'all 3 restored after clear');
""" % (json.dumps(data_json), js_code)

    proc = subprocess.run(["node", "-e", harness], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout
