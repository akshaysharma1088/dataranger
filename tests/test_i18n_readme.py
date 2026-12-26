"""Verify the Spanish quickstart README link, relative targets, and CLI commands."""
from pathlib import Path
import re
import shlex

import duckdb
import pandas as pd

from dataranger.cli import build_parser, main


ROOT = Path(__file__).resolve().parents[1]
SPANISH_README = ROOT / "docs" / "i18n" / "README.es.md"


def _extract_dataranger_invocations(markdown_text: str) -> list[list[str]]:
    invocations: list[list[str]] = []
    for block in re.findall(r"```bash\n(.*?)```", markdown_text, flags=re.DOTALL):
        lines: list[str] = []
        buf = ""
        for raw_line in block.splitlines():
            stripped = raw_line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if stripped.endswith("\\"):
                buf += stripped[:-1].rstrip() + " "
            else:
                lines.append(buf + stripped)
                buf = ""
        if buf:
            lines.append(buf.strip())

        for line in lines:
            inner = re.fullmatch(r'eval "\$\((dataranger .+)\)".*', line)
            cmd = inner.group(1) if inner else line
            tokens = shlex.split(cmd, comments=True)
            if tokens and tokens[0] == "dataranger":
                invocations.append(tokens[1:])
    return invocations


def test_main_readme_links_to_spanish_quickstart():
    readme_head = "\n".join((ROOT / "README.md").read_text(encoding="utf-8").splitlines()[:40])
    assert "docs/i18n/README.es.md" in readme_head
    assert SPANISH_README.is_file()
    first_line = SPANISH_README.read_text(encoding="utf-8").splitlines()[0]
    assert first_line == "# DataRanger: Inicio rápido (Español)"


def test_spanish_quickstart_relative_links_resolve():
    text = SPANISH_README.read_text(encoding="utf-8")
    links = re.findall(r"\]\(([^)]+)\)", text)
    assert links
    for target in links:
        if target.startswith(("http://", "https://", "#")):
            continue
        path_part = target.split("#", 1)[0]
        resolved = (SPANISH_README.parent / path_part).resolve()
        assert resolved.exists(), f"Broken relative link in README.es.md: {target}"


def test_spanish_quickstart_commands_parse_and_run(tmp_path, monkeypatch):
    text = SPANISH_README.read_text(encoding="utf-8")
    invocations = _extract_dataranger_invocations(text)
    subcommands = {argv[0] for argv in invocations}
    assert {"demo", "patrol", "totals", "calibrate", "completion"} <= subcommands

    parser = build_parser()
    db_totals = []
    db_patrols = []
    for argv in invocations:
        parsed = parser.parse_args(argv)
        assert parsed.command == argv[0]
        if parsed.command == "totals" and parsed.db:
            db_totals.append(parsed)
        elif parsed.command == "patrol" and parsed.db:
            db_patrols.append(parsed)

    assert len(db_totals) == 1 and len(db_patrols) == 1
    out_table = db_totals[0].out_table
    manifest_table = db_patrols[0].manifest_table
    assert out_table and manifest_table
    assert out_table == manifest_table

    monkeypatch.chdir(tmp_path)
    raw = pd.DataFrame([
        {"payment_id": "p1", "customer_id": "c1", "booking_date": "2026-11-01", "channel": "web", "amount": 100.0},
        {"payment_id": "p2", "customer_id": "c1", "booking_date": "2026-11-02", "channel": "web", "amount": 150.0},
    ])
    con = duckdb.connect()
    con.register("raw_df", raw)
    con.execute("copy raw_df to 'raw_payments.parquet' (format parquet)")
    con.close()
    raw.to_csv(tmp_path / "payments.csv", index=False)
    pd.DataFrame([{"customer_id": "c1"}]).to_csv(tmp_path / "customers.csv", index=False)

    rc_totals = main([
        "totals", "--facts-file", "raw_payments.parquet", "--out", "control_totals.csv",
        "--date", "booking_date", "--segment", "channel", "--amount", "amount",
    ])
    assert rc_totals == 0
    assert (tmp_path / "control_totals.csv").is_file()

    rc_patrol = main([
        "patrol", "--facts-file", "payments.csv", "--ref-file", "customers.csv",
        "--manifest-file", "control_totals.csv", "--key", "payment_id", "--reference", "customer_id",
        "--date", "booking_date", "--segment", "channel", "--amount", "amount",
        "--out", str(tmp_path / "report"),
    ])
    assert rc_patrol == 0
    assert (tmp_path / "report" / "dashboard.html").is_file()
