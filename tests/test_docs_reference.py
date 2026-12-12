from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_reference_doc_covers_exit_codes_and_report_files() -> None:
    ref = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
    for token in (
        "`0`",
        "`1`",
        "`2`",
        "--fail-on-escalate",
        "dashboard.html",
        "audit.jsonl",
        "incidents.csv",
        "fixed_version.csv",
        "metadata.csv",
        "resolutions.jsonl",
        "partition",
        "problems",
        "decision",
        "action",
        "tier",
        "residual",
        "runbook",
    ):
        assert token in ref, f"missing {token!r} in docs/reference.md"


def test_mkdocs_nav_includes_reference() -> None:
    mkdocs_yml = (ROOT / "mkdocs.yml").read_text(encoding="utf-8")
    assert "reference.md" in mkdocs_yml
