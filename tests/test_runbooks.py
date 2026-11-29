"""Runbooks, read mode (#123): the right section of a team's own documents next to each escalated incident."""
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

from dataranger import runbooks as rb
from dataranger.bench import generate, inject
from dataranger.cli import main
from dataranger.patrol import Mapping, patrol, write_outputs

SAMPLES = Path(__file__).resolve().parent.parent / "examples" / "runbooks"
START = date(2026, 9, 1)  # fixed, so the planted problems do not move with the calendar

# (table, problems that fired, chosen fix) -> the file a person would want to be shown.
LABELLED = [
    ("gold.payments", ["duplicate_keys", "reconcile_gap"], "dedupe", "finance/payments-duplicates.md"),
    ("gold.payments", ["duplicate_keys"], "dedupe", "finance/payments-duplicates.md"),
    ("gold.payments", ["duplicate_rows", "reconcile_gap"], "dedupe_business", "finance/payments-duplicates.md"),
    ("gold.payments", ["duplicate_keys", "duplicate_rows", "reconcile_gap"], "dedupe", "finance/payments-duplicates.md"),
    ("PAYMENTS", ["duplicate_rows"], "none", "finance/payments-duplicates.md"),
    ("orders", ["duplicate_keys"], "dedupe", "orders-duplicates.md"),
    ("sales.orders", ["duplicate_keys", "reconcile_gap"], "dedupe", "orders-duplicates.md"),
    ("gold.payments", ["missing_partition"], "none", "finance/missing-day.md"),
    ("gold.payments", ["missing_partition"], "reload", "finance/missing-day.md"),
    ("PAYMENTS", ["missing_partition", "volume_drop"], "none", "finance/missing-day.md"),
    ("gold.payments", ["orphan_keys"], "quarantine", "unknown-customers.docx"),
    ("gold.payments", ["orphan_keys", "reconcile_gap"], "quarantine", "unknown-customers.docx"),
    ("gold.payments", ["scale_shift", "reconcile_gap"], "rescale", "finance/amounts-in-cents.txt"),
    ("gold.payments", ["scale_shift"], "none", "finance/amounts-in-cents.txt"),
    ("gold.payments", ["reconcile_gap"], "none", "finance/month-end-close.md"),
    ("gold.payments", ["volume_drop"], "none", "volume-checks.md"),
    ("gold.payments", ["volume_rise"], "none", "volume-checks.md"),
    ("gold.payments", ["mix_drop", "reconcile_gap"], "none", "volume-checks.md"),
    ("gold.payments", ["null_spike"], "none", "schema-changes.md"),
    ("gold.payments", None, None, "schema-changes.md"),  # a table-level schema change
]


def _incident(detectors, action):
    if detectors is None:
        return {"table_level": True, "decision": "escalate", "detectors": None, "chosen": None}
    return {"decision": "escalate", "detectors": detectors, "chosen": {"action": action} if action else None}


def _hit_rates():
    sections, notes = rb.load(SAMPLES)
    assert not notes
    index = rb.Index(sections)
    first = top3 = 0
    for table, detectors, action, want in LABELLED:
        files = [h["file"] for h in index.search(*rb.query(_incident(detectors, action), table))]
        first += bool(files) and files[0] == want
        top3 += want in files
    return first / len(LABELLED), top3 / len(LABELLED)


def test_the_sample_runbooks_come_back_for_the_incidents_they_describe():
    """The figures quoted in the README. The samples and the labels are ours, so this is a floor, not a benchmark."""
    at_1, at_3 = _hit_rates()
    assert at_3 >= 0.95 and at_1 >= 0.85, (at_1, at_3)


def test_word_markdown_and_text_are_read_with_their_headings():
    sections, _ = rb.load(SAMPLES)
    by_file = {}
    for s in sections:
        by_file.setdefault(s.file, []).append(s.heading)
    assert by_file["unknown-customers.docx"] == ["Unknown customers on payments", "What it looks like", "What to do", "Escalation"]
    assert "Resolution" in by_file["finance/payments-duplicates.md"]
    assert "WHAT TO DO" in by_file["finance/amounts-in-cents.txt"]


def _pdf(path: Path, lines: list[str]) -> None:
    """A one-page PDF with plain text, written by hand so the test needs no PDF writer."""
    text = " ".join(f"({line}) Tj T*" for line in lines)
    stream = f"BT /F1 12 Tf 14 TL 72 720 Td {text} ET".encode()
    objs = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
            b"/Resources << /Font << /F1 5 0 R >> >> >>",
            b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    out, offsets = b"%PDF-1.4\n", []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1) + b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    path.write_bytes(out)


def test_a_pdf_is_read_with_its_page_number(tmp_path):
    pytest.importorskip("pypdf")
    _pdf(tmp_path / "refunds.pdf", ["Duplicate refunds", "", "Remove the duplicate refund and keep the latest copy.",
                                    "A refund posted twice must be deduplicated before the close."])
    sections, notes = rb.load(tmp_path)
    assert not notes and sections and all(s.page == 1 for s in sections)
    hits = rb.Index(sections).search(*rb.query(_incident(["duplicate_keys"], "dedupe"), "refunds"))
    assert hits and hits[0]["file"] == "refunds.pdf" and hits[0]["page"] == 1
    assert rb.label(hits[0]).endswith("page 1")


def test_a_file_that_cannot_be_read_is_a_note_not_a_failure(tmp_path):
    (tmp_path / "broken.docx").write_bytes(b"this is not a zip file")
    with zipfile.ZipFile(tmp_path / "empty.docx", "w") as z:
        z.writestr("unrelated.txt", "no document part")
    (tmp_path / "good.md").write_text("# Duplicate payments\n\nRemove the duplicate and keep the latest copy.\n", encoding="utf-8")
    (tmp_path / "~$lock.docx").write_bytes(b"word lock file, ignored")
    sections, notes = rb.load(tmp_path)
    assert [s.file for s in sections] == ["good.md"]
    assert len(notes) == 2 and all(n.startswith("skipped runbook ") for n in notes)


def test_a_folder_about_something_else_shows_nothing(tmp_path):
    (tmp_path / "leave.md").write_text("# Holiday policy\n\nBook leave two weeks ahead. Duplicate bookings are merged.\n",
                                       encoding="utf-8")
    incidents = [_incident(["duplicate_keys", "reconcile_gap"], "dedupe")]
    assert rb.attach(incidents, tmp_path, table="gold.payments") == []
    assert incidents[0]["runbooks"] == []


def test_a_missing_folder_is_a_clear_error(tmp_path):
    with pytest.raises(ValueError, match="is not a folder"):
        rb.attach([], tmp_path / "nowhere")


def _patrol():
    case = inject(generate(7, "small", start=START))
    return patrol(case.warehouse["transactions"], case.warehouse["customers"], case.manifest, Mapping())


def test_runbooks_change_no_decision_and_only_touch_escalated_incidents():
    plain, with_books = _patrol(), _patrol()
    rb.attach(with_books.incidents, SAMPLES, table="demo.payments_daily")
    strip = lambda r: {k: v for k, v in r.items() if k != "runbooks"}
    assert [strip(r) for r in with_books.incidents] == plain.incidents
    for r in with_books.incidents:
        assert ("runbooks" in r) == (r["decision"] == "escalate")
    assert any(r.get("runbooks") for r in with_books.incidents)


def test_matches_reach_the_dashboard_the_csv_and_the_audit_log(tmp_path):
    res = _patrol()
    rb.attach(res.incidents, SAMPLES, table="demo.payments_daily")
    write_outputs(res, tmp_path, table="demo.payments_daily")
    csv = (tmp_path / "incidents.csv").read_text(encoding="utf-8")
    assert csv.splitlines()[0].endswith(",runbook") and ".md" in csv
    audit = [json.loads(line) for line in (tmp_path / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    shown = [h for r in audit for h in r.get("runbooks", [])]
    assert shown and {"file", "heading", "page", "text", "score"} <= set(shown[0])
    page = (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert "From your runbooks" in page and shown[0]["file"] in page


def test_without_the_flag_the_outputs_are_as_before(tmp_path):
    write_outputs(_patrol(), tmp_path, table="demo.payments_daily")
    assert "runbook" not in (tmp_path / "incidents.csv").read_text(encoding="utf-8").splitlines()[0]
    assert '"runbooks"' not in (tmp_path / "audit.jsonl").read_text(encoding="utf-8")


def test_the_patrol_command_takes_a_runbooks_folder(tmp_path, capsys):
    case = inject(generate(7, "small", start=START))
    files = {}
    for name, frame in (("facts", case.warehouse["transactions"]), ("refs", case.warehouse["customers"]),
                        ("totals", case.manifest)):
        files[name] = tmp_path / f"{name}.csv"
        frame.to_csv(files[name], index=False)
    (tmp_path / "books").mkdir()
    (tmp_path / "books" / "broken.docx").write_bytes(b"not a zip")
    for src in SAMPLES.rglob("*.md"):
        (tmp_path / "books" / src.name).write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    code = main(["patrol", "--facts-file", str(files["facts"]), "--ref-file", str(files["refs"]),
                 "--manifest-file", str(files["totals"]), "--table", "gold.payments", "--out", str(tmp_path / "out"),
                 "--runbooks", str(tmp_path / "books"), "--json"])
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert code == 0 and payload["runbooks"] and payload["runbooks"][0]["matches"][0]["file"].endswith(".md")
    assert "skipped runbook broken.docx" in captured.err


def test_a_runbooks_path_that_is_not_a_folder_stops_the_patrol(tmp_path):
    case = inject(generate(7, "small", start=START))
    for name, frame in (("f", case.warehouse["transactions"]), ("r", case.warehouse["customers"]), ("t", case.manifest)):
        frame.to_csv(tmp_path / f"{name}.csv", index=False)
    with pytest.raises(SystemExit, match="is not a folder"):
        main(["patrol", "--facts-file", str(tmp_path / "f.csv"), "--ref-file", str(tmp_path / "r.csv"),
              "--manifest-file", str(tmp_path / "t.csv"), "--out", str(tmp_path / "out"),
              "--runbooks", str(tmp_path / "missing")])


def test_the_mcp_patrol_tools_return_the_sections(tmp_path):
    from dataranger.mcp_server import get_incident, patrol_files

    case = inject(generate(7, "small", start=START))
    for name, frame in (("f", case.warehouse["transactions"]), ("r", case.warehouse["customers"]), ("t", case.manifest)):
        frame.to_csv(tmp_path / f"{name}.csv", index=False)
    args = dict(facts_file=str(tmp_path / "f.csv"), ref_file=str(tmp_path / "r.csv"),
                manifest_file=str(tmp_path / "t.csv"), category="category")
    with_books = patrol_files(**args, out_dir=str(tmp_path / "a"), runbooks_dir=str(SAMPLES))
    plain = patrol_files(**args, out_dir=str(tmp_path / "b"))
    matched = [i for i in with_books["needs_a_person"] if i["runbooks"]]
    assert matched and set(matched[0]["runbooks"][0]) == {"file", "heading", "page", "text"}
    assert all("runbooks" not in i for i in plain["all_incidents"])
    strip = lambda items: [{k: v for k, v in i.items() if k != "runbooks"} for i in items]
    assert strip(with_books["all_incidents"]) == plain["all_incidents"]  # the same decisions either way
    full = get_incident(with_books["outputs"]["folder"], matched[0]["partition"])
    assert full["runbooks"][0]["text"]
    with pytest.raises(ValueError, match="is not a folder"):
        patrol_files(**args, out_dir=str(tmp_path / "c"), runbooks_dir=str(tmp_path / "missing"))


def test_the_demo_takes_a_runbooks_folder(tmp_path):
    assert main(["demo", "--out", str(tmp_path), "--runbooks", str(SAMPLES)]) == 0
    assert "From your runbooks" in (tmp_path / "dashboard.html").read_text(encoding="utf-8")
    assert "runbook" in (tmp_path / "incidents.csv").read_text(encoding="utf-8").splitlines()[0]
