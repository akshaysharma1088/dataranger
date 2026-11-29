"""A short Markdown summary of a patrol, for CI job summaries, pull request comments and chat."""
from __future__ import annotations


def markdown(res, table: str, report: str | None = None, limit: int = 20) -> str:
    counts = {d: sum(r["decision"] == d for r in res.incidents)
              for d in ("auto-fixed", "no action needed", "escalate", "still open")}
    still_open = f", {counts['still open']} still waiting on late data" if counts["still open"] else ""
    lines = [
        f"## DataRanger patrol: `{table}`",
        "",
        f"**{len(res.incidents)} incidents** across {len(res.days)} days and {res.rows:,} rows: "
        f"{counts['auto-fixed']} fix proven safe, {counts['no action needed']} checked and left alone, "
        f"**{counts['escalate']} need a person**{still_open}.",
    ]
    escalated = [r for r in res.incidents if r["decision"] == "escalate"]
    if escalated:
        with_runbooks = any("runbooks" in r for r in escalated)  # the patrol ran with --runbooks
        head = "| Partition | Problems | Best-supported fix |" + (" Runbook |" if with_runbooks else "")
        lines += ["", "### Needs a person", "", head, "|---|---|---|" + ("---|" if with_runbooks else "")]

        def runbook(r):
            if not with_runbooks:
                return ""
            from .runbooks import label
            return f" {label(r['runbooks'][0]).replace('|', '/')} |" if r.get("runbooks") else " |"

        for r in escalated[:limit]:
            if r.get("table_level"):  # schema changes always go to a person
                lines.append("| whole table | a column was renamed or changed type upstream | none: a person applies the fix |"
                             + runbook(r))
                continue
            chosen = r.get("chosen") or {}
            problems = ", ".join(r.get("detectors") or []) or "unknown"
            lines.append(f"| {r.get('partition')} | {problems} | {chosen.get('fix') or 'none proven'} |" + runbook(r))
        if len(escalated) > limit:
            lines.append(f"| ... | {len(escalated) - limit} more in the report | |" + (" |" if with_runbooks else ""))
    else:
        lines += ["", "Nothing needs a person."]
    held = [r for r in res.incidents if r.get("restricted_by")]
    if held:
        lines += ["", f"{len(held)} proven fix{'es were' if len(held) != 1 else ' was'} held for a person by the playbook: "
                  + "; ".join(f"{r['partition']} ({r['restricted_by']['rule']})" for r in held[:limit]) + "."]
    lines += ["", "No data was modified. Proposed fixes are in `fixed_version.csv` for review."]
    if report:
        lines.append(f"Full report: `{report}`")
    return "\n".join(lines) + "\n"
