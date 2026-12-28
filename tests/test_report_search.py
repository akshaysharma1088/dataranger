"""Search, keyboard navigation, incident links and CSV downloads in the dashboard queue."""
from __future__ import annotations

import csv
import io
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
    assert "<kbd>j</kbd>" in html[search_pos:list_pos]
    assert ".shortcuts{display:none}" in print_block
    search_wrap = html[search_pos:html.index("</div>", search_pos)]
    assert 'id="download" disabled>Download CSV</button>' in search_wrap
    assert "No incidents match." in html


def test_demo_dashboard_includes_search_field(tmp_path):
    assert main(["demo", "--out", str(tmp_path)]) == 0
    html = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert 'id="search"' in html
    assert 'aria-label="Filter incidents' in html


def _run_dashboard(checks, fragment="", *, incidents=None):
    html = render(_sample_incidents() if incidents is None else incidents, title="Patrol", run_date="2026-11-26")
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
    focus() { document.activeElement = this; },
    scrollIntoView() { scrolled = true; },
  };
}
const els = {
  data: { textContent: DATA_TEXT },
  search: makeEl('search'),
  download: makeEl('download'),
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
// Rebuild the button stubs when list() replaces the displayed rows.
let buttons = [];
els.list.contains = target => target === els.list || buttons.includes(target);
els.list.querySelectorAll = () => {
  buttons = Array.from(els.list.innerHTML.matchAll(/data-i="([0-9]+)" aria-current="(true|false)"/g),
    ([, i, current]) => ({ ...makeEl('item'), dataset: { i }, current: current === 'true' }));
  return buttons;
};
global.document = {
  body: makeEl('body'),
  getElementById: id => els[id] || makeEl(id),
  querySelectorAll: sel => sel === '[data-tab]' ? tabBtns : sel === '#list .item' ? buttons : [],
  querySelector: sel => sel === '.item[aria-current="true"]' ? buttons.find(b => b.current) : null,
};
const location = new URL('file:///report/dashboard.html' + %s);
const history = { replaceState(state, title, url) { location.href = url; } };
const events = {};
let scrolled = false;
global.window = { location, history, addEventListener(name, fn) { events[name] = fn; },
                  matchMedia: () => ({ matches: false }) };
%s
function visibleItems() {
  return (els.list.innerHTML.match(/class="item"/g) || []).length;
}
function assert(cond, msg) { if (!cond) throw new Error(msg); }
function press(key, target = document.body, options = {}) {
  let prevented = false;
  events.keydown?.({key, target, ...options, preventDefault() { prevented = true; }});
  return prevented;
}
""" % (json.dumps(data_json), json.dumps(fragment), js_code)

    proc = subprocess.run(["node", "-e", harness + checks], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    return proc.stdout


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_dashboard_search_filters_by_date_segment_problem_and_tab():
    _run_dashboard("""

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
""")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_shortcuts_follow_visible_rows_and_focus_the_open_incident():
    fixed, duplicate, mix = _sample_incidents()
    _run_dashboard("""
els.search.value = '2026-11';
els.search.listeners.input[0]();
assert(visibleItems() === 2, 'only November incidents in Needs you');
function check(key, i) {
  scrolled = false;
  assert(press(key), 'handled ' + key);
  const current = buttons.find(b => b.current);
  assert(current.dataset.i === String(i) && location.hash === '#incident=' + i, 'selected ' + i);
  assert(document.activeElement === current && scrolled, 'visible focus on ' + i);
  assert(els.detail.innerHTML.includes('<h2>' + fmtDate(inc[i].partition) + '</h2>'), 'opened ' + i);
}
check('j', 3);
check('ArrowDown', 3);
check('k', 0);
check('ArrowDown', 3);
check('ArrowUp', 0);
buttons[1].onclick({detail: 0});
assert(document.activeElement === buttons[1] && buttons[1].current, 'keyboard activation retains focus');
els.search.value = 'duplicate';
els.search.listeners.input[0]();
check('k', 0);
els.search.value = 'no-match';
els.search.listeners.input[0]();
assert(!press('j') && location.hash === '#incident=0', 'empty results leave selection alone');
els.search.focus();
focusIncident();
assert(document.activeElement === els.search, 'no row to focus');
""", incidents=[duplicate, dict(fixed, partition="2026-11-24"), dict(mix, partition="2026-12-01"), mix])


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_arrows_leave_detail_scrolling_and_shift_selection_alone():
    _run_dashboard("""
const detailButton = els.detail.querySelector('.copy-link');
detailButton.tagName = 'BUTTON';
for (const key of ['ArrowDown', 'ArrowUp']) {
  assert(!press(key, detailButton), 'scroll the detail panel');
  assert(!press(key, document.body, {shiftKey:true}), 'extend selection on page');
  assert(!press(key, buttons[0], {shiftKey:true}), 'extend selection in list');
}
assert(buttons[0].current && location.hash === '', 'same incident');
assert(press('j', detailButton) && buttons[1].current, 'j still works from detail');
assert(press('ArrowUp', buttons[1]) && buttons[0].current, 'arrow works inside the list');
""")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_shortcuts_focus_search_and_leave_typing_and_modifiers_alone():
    _run_dashboard("""
assert(press('/') && document.activeElement === els.search && els.search.value === '', 'focus search');
els.search.tagName = 'INPUT';
els.search.value = 'duplicate';
const keys = ['j', 'k', 'ArrowDown', 'ArrowUp', '/'];
for (const key of keys) {
  for (const field of [els.search, {tagName:'TEXTAREA'}, {tagName:'SELECT'}, {isContentEditable:true}])
    assert(!press(key, field), 'typing ' + key);
}
for (const flag of ['ctrlKey', 'altKey', 'metaKey', 'isComposing', 'defaultPrevented']) {
  for (const key of keys) assert(!press(key, {}, {[flag]:true}), flag + ' with ' + key);
  els.search.listeners.keydown[0]({key:'Escape', [flag]:true});
}
assert(els.search.value === 'duplicate' && location.hash === '', 'search and selection unchanged');
""")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_incident_link_opens_the_right_tab_and_tracks_selection():
    _run_dashboard("""
assert(tabBtns.find(b => b.dataset.tab === 'fixed').attrs['aria-selected'], 'fixed tab');
assert(els.list.innerHTML.includes('data-i="0" aria-current="true"'), 'first incident selected');
const heading = '<h2>' + fmtDate('2026-10-28') + '</h2>';
assert(els.detail.innerHTML.includes(heading) && scrolled, 'linked detail in view');
assert(els.detail.innerHTML.includes('>Copy link</button>'), 'copy button');
select(2, true);
assert(location.href === 'file:///report/dashboard.html#incident=2', 'trail replaces fragment');
select(1);
assert(location.hash === '#incident=1', 'list replaces fragment');
location.hash = '#incident=0';
events.hashchange();
assert(els.detail.innerHTML.includes(heading), 'follow a new link in the same page');
""", fragment="#incident=0")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
@pytest.mark.parametrize("fragment", ["#gate", "#incident=", "#incident=-1", "#incident=0x", "#incident=3"])
def test_invalid_incident_link_keeps_default_selection(fragment):
    _run_dashboard("""
assert(els.list.innerHTML.includes('data-i="1" aria-current="true"'), 'default incident');
assert(visibleItems() === 2 && !scrolled, 'default tab without scrolling');
""", fragment=fragment)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_copy_link_includes_the_default_selection():
    _run_dashboard("""
let copied;
window.navigator = { clipboard: { writeText(text) { copied = text; } } };
copyLink().then(() => {
  assert(copied === 'file:///report/dashboard.html#incident=1', 'copy default selection');
  assert(els.toast.textContent === 'Link copied', 'announce success');
  clearTimeout(els.toast._t);
});
""")


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
@pytest.mark.parametrize("with_runbooks", [False, True])
def test_csv_download_uses_visible_rows_and_quotes_spreadsheet_cells(with_runbooks):
    incidents = _sample_incidents()
    awkward = 'scale, "é"\r\nshift'
    if with_runbooks:
        incidents[0]["runbooks"] = [{"file": "ops.pdf", "heading": "Totals", "page": 3}, {"file": "other.md"}]
    incidents[0]["chosen"]["action"] = awkward
    incidents[1]["detectors"] = ["=1", "duplicate_keys"]
    incidents[2]["detectors"] = ["+2"]
    incidents[2]["chosen"] = {"action": "-3", "tier": "@four", "fix": "none()"}
    output = _run_dashboard("""
const button = els.download;
const files = [];
document.createElement = tag => ({click() {
  assert(tag === 'a', 'temporary link');
  files.push([this.download, this.href]);
}});
URL.createObjectURL = blob => blob;
URL.revokeObjectURL = () => {};
global.setTimeout = fn => fn();
assert(!button.disabled, 'initial download');
button.onclick();
els.search.value = 'ach';
els.search.listeners.input[0]();
assert(button.disabled, 'no matches');
tabBtns.find(b => b.dataset.tab === 'fixed').onclick();
assert(!button.disabled, 'matching tab');
button.onclick();
tabBtns.find(b => b.dataset.tab === 'all').onclick();
button.onclick();
Promise.all(files.map(async ([name, blob]) => [name, await blob.text()]))
  .then(result => console.log(JSON.stringify(result)));
""", incidents=incidents)
    needs, fixed, filtered = json.loads(output)
    assert [needs[0], fixed[0], filtered[0]] == ["incidents-needs-you.csv", "incidents-fixed.csv", "incidents-all.csv"]
    header = ["partition", "problems", "decision", "action", "tier", "residual", "check_first"]
    if with_runbooks:
        header.append("runbook")
    no_hit = [""] if with_runbooks else []
    first_hit = ['ops.pdf, "Totals", page 3'] if with_runbooks else []
    assert list(csv.reader(io.StringIO(needs[1], newline=""))) == [
        header,
        ["2026-11-23", "'=1; duplicate_keys", "escalate", "", "", "", "1", *no_hit],
        ["2026-11-25", "'+2", "escalate", "'-3", "'@four", "", "2", *no_hit],
    ]
    assert filtered[1] == fixed[1]
    assert list(csv.reader(io.StringIO(fixed[1], newline=""))) == [
        header, ["2026-10-28", "scale_shift; reconcile_gap", "auto-fixed", awkward, "auto", "0", "", *first_hit],
    ]


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_two_step_fix_is_named_step_by_step_not_as_its_first_step():
    two_step = "dedupe(key=txn_id) then dedupe_business()"
    incident = {
        "partition": "2026-11-23",
        "decision": "escalate",
        "detectors": ["duplicate_keys", "duplicate_rows", "reconcile_gap"],
        "table_level": False,
        "context": {"alerts": [{"detector": "duplicate_keys", "extra_rows": 20}], "channels": {}},
        "chosen": {"fix": two_step, "residual": 0.0, "tier": "auto"},
        "candidates": [
            {"fix": "dedupe(key=txn_id)", "residual": 0.0, "tier": "auto", "table_fingerprint": "41d3ff22be"},
            {"fix": two_step, "residual": 0.0, "tier": "auto", "table_fingerprint": "41d3ff22be"},
        ],
    }
    _run_dashboard("""
const html = els.detail.innerHTML;
const single = 'Remove duplicate keys, keep the first copy';
const both = single + ', then remove rows re-sent under new keys';
assert(fixName('dedupe(key=txn_id)') === single, 'single step: ' + fixName('dedupe(key=txn_id)'));
assert(fixName('%s') === both, 'two steps: ' + fixName('%s'));
assert(html.includes('<td>' + single + '<div'), 'single-step row is labelled');
assert(html.includes('<td>' + both + ' <span class="badge'), 'two-step row names both steps and is chosen');
assert(html.includes('Approve: ' + both.toLowerCase()), 'approve button names both steps');
""" % (two_step, two_step), incidents=[incident])


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_same_result_points_to_first_displayed_fix_across_an_unrelated_row():
    import pandas as pd

    from dataranger.repair.verify import table_fingerprint

    rows = pd.DataFrame({"txn_id": [1, 1], "customer_id": [7, 7], "channel": ["card", "card"],
                         "category": ["travel", "travel"], "amount": [10, 10]})
    first = table_fingerprint(rows.drop_duplicates("txn_id", keep="first"))
    last = table_fingerprint(rows.drop_duplicates("txn_id", keep="last"))
    incident = _sample_incidents()[1]
    # Deliberately vary residuals to exercise display order rather than input order.
    incident["candidates"] = [
        {"fix": "dedupe(keep=last, key=txn_id)", "residual": 0.2, "table_fingerprint": last},
        {"fix": "none()", "residual": 0.1, "table_fingerprint": table_fingerprint(rows)},
        {"fix": "dedupe(key=txn_id) then dedupe_business()", "residual": 0, "table_fingerprint": first},
    ]
    incident["chosen"] = incident["candidates"][0]
    _run_dashboard("""
const rows = els.detail.innerHTML.split('</tr>').filter(row => row.includes('class="gap"'));
assert(rows.length === 3, 'all attempts remain visible');
assert(!rows[0].includes('Same result') && !rows[1].includes('Same result'), 'only repeats get a note');
assert(rows[2].includes('Chosen'), 'the badge stays on the repeated result');
assert(rows[2].includes('Same result as Remove duplicate keys, keep the first copy, then remove rows re-sent under new keys'),
       'refer to the full name of the first displayed match');
""", incidents=[incident])


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_same_result_skips_missing_fingerprints_and_compares_more_than_the_preview():
    incident = _sample_incidents()[1]
    incident["candidates"] = [
        {"fix": "none()", "residual": 0},
        {"fix": "dedupe_business()", "residual": 0},
        {"fix": "dedupe(key=txn_id)", "residual": 0, "table_fingerprint": ""},
        {"fix": "dedupe(keep=last, key=txn_id)", "residual": 0, "table_fingerprint": ""},
        {"fix": "trim(to=2)", "residual": 0, "table_fingerprint": "a" * 64},
        {"fix": "trim(to=3)", "residual": 0, "table_fingerprint": "a" * 63 + "b"},
    ]
    tied = _sample_incidents()[2]
    a, b = incident["candidates"][-2:]
    tied["candidates"] = [a, b, dict(a, fix="dedupe_business()"), dict(a, fix="none()")]
    tied["chosen"] = {"ambiguous_tie": True, "tie_candidates": [a, b]}
    _run_dashboard("""
assert(!els.detail.innerHTML.includes('Same result'), 'no matching fingerprints');
sel = 1;
detail();
const html = els.detail.innerHTML;
assert(html.split('Same result as Trim back to 2 rows').length === 3, 'both repeats point to the first fix');
assert(html.split('>Tied</span>').length === 5, 'all four tied badges remain');
sel = 0;
detail();
assert(!els.detail.innerHTML.includes('Same result'), 'matches do not carry over between incidents');
""", incidents=[incident, tied])


def test_dashboard_has_accessible_theme_toggle_and_light_print():
    html = render(_sample_incidents(), title="Patrol", run_date="2026-11-26")
    aside = html[html.index('<aside class="side">'):html.index("</aside>")]
    assert 'id="theme-toggle"' in aside
    tag = aside[aside.rindex("<button", 0, aside.index('id="theme-toggle"')):aside.index("</button>", aside.index('id="theme-toggle"')) + 9]
    assert 'type="button"' in tag
    assert 'aria-label="' in tag
    assert 'aria-pressed="' in tag
    print_block = html[html.index("@media print{"):]
    print_block = print_block[:print_block.index("</style>")]
    assert ".side," in print_block and "display:none" in print_block
    assert "color-scheme:light" in print_block


@pytest.mark.skipif(shutil.which("node") is None, reason="node not available")
def test_theme_toggle_persists_and_handles_blocked_storage():
    html = render(_sample_incidents(), title="Patrol", run_date="2026-11-26")
    data_json = html.split('<script type="application/json" id="data">')[1].split("</script>")[0]
    js_code = html.split(f'<script type="application/json" id="data">{data_json}</script><script>')[1].split(
        "</script>"
    )[0]
    script = """
const assert = require('assert');
function runScenario({ saved = null, blockStorage = false, systemDark = false }) {
  const store = new Map();
  if (saved !== null) store.set('dataranger-theme', saved);
  const rootAttrs = {};
  const els = {};
  function makeEl(id) {
    return {
      id, value: '', innerHTML: '', textContent: '', dataset: {}, classList: { add(){}, remove(){} },
      attrs: {}, listeners: {},
      setAttribute(k, v) { this.attrs[k] = v; },
      addEventListener(ev, fn) { (this.listeners[ev] = this.listeners[ev] || []).push(fn); },
      querySelectorAll() { return []; },
      querySelector() { return { textContent: '' }; },
      focus() {}, scrollIntoView() {},
    };
  }
  const getEl = id => (els[id] = els[id] || makeEl(id));
  els.data = { textContent: %s };
  const localStorage = {
    getItem(k) { if (blockStorage) throw new Error('SecurityError'); return store.has(k) ? store.get(k) : null; },
    setItem(k, v) { if (blockStorage) throw new Error('SecurityError'); store.set(k, v); },
  };
  global.document = {
    body: makeEl('body'),
    documentElement: {
      getAttribute(k) { return rootAttrs[k] ?? null; },
      setAttribute(k, v) { rootAttrs[k] = v; },
    },
    getElementById: getEl,
    querySelectorAll: () => [],
    querySelector: () => null,
  };
  global.window = {
    location: new URL('file:///report/dashboard.html'),
    history: { replaceState() {} },
    localStorage,
    addEventListener() {},
    matchMedia: q => ({ matches: systemDark && q.includes('dark'), addEventListener() {} }),
  };
  eval(%s);
  return { btn: getEl('theme-toggle'), rootAttrs, store };
}

// No saved choice follows system light, and click switches to dark and persists.
let s = runScenario({});
assert.strictEqual(s.rootAttrs['data-theme'], undefined);
assert.strictEqual(s.btn.textContent, 'Dark mode');
assert.strictEqual(s.btn.attrs['aria-pressed'], 'false');
s.btn.listeners.click[0]();
assert.strictEqual(s.rootAttrs['data-theme'], 'dark');
assert.strictEqual(s.store.get('dataranger-theme'), 'dark');
assert.strictEqual(s.btn.textContent, 'Light mode');
assert.strictEqual(s.btn.attrs['aria-pressed'], 'true');
assert.strictEqual(s.btn.attrs['aria-label'], 'Switch to light theme');

// Saved dark is applied on load, and clicking switches back to light.
s = runScenario({ saved: 'dark' });
assert.strictEqual(s.rootAttrs['data-theme'], 'dark');
assert.strictEqual(s.btn.textContent, 'Light mode');
s.btn.listeners.click[0]();
assert.strictEqual(s.rootAttrs['data-theme'], 'light');
assert.strictEqual(s.store.get('dataranger-theme'), 'light');

// Blocked storage (private / strict file://) does not break rendering or toggling.
s = runScenario({ blockStorage: true, systemDark: true });
assert.strictEqual(s.rootAttrs['data-theme'], undefined);
assert.strictEqual(s.btn.textContent, 'Light mode');
s.btn.listeners.click[0]();
assert.strictEqual(s.rootAttrs['data-theme'], 'light');
assert.strictEqual(s.btn.textContent, 'Dark mode');
""" % (json.dumps(data_json), json.dumps(js_code))
    proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=False)
    assert proc.returncode == 0, proc.stderr + proc.stdout
