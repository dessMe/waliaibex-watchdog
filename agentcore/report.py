# Report rendering. Produces a Markdown file and a JSON dump of every
# finding, sorted by severity.

from __future__ import annotations
import os, json                                       # File operations.
from .finding import Finding                          # Finding dataclass.

# Sort order: critical first, info last.
SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def render_markdown(findings: list[Finding], program: str, scope_note: str = "") -> str:
    # Sort findings by severity before rendering.
    findings = sorted(findings, key=lambda f: SEV_ORDER.get(f.severity, 5))

    lines = [f"# Findings — {program}", ""]

    # Optional scope note. Useful to document what was in scope.
    if scope_note:
        lines += [f"_{scope_note}_", ""]

    lines += [f"**Total:** {len(findings)}", ""]

    # One section per finding.
    for f in findings:
        lines += [
            f"## [{f.severity.upper()}] {f.type} — {f.url or f.target}",
            "",
            f"- **ID:** `{f.id}`",
            f"- **Target:** `{f.url or f.target}`",
            f"- **Discovered:** {f.discovered_at:.0f}",
            f"- **Evidence:** {f.evidence}",
        ]
        if f.cve:
            lines.append(f"- **CVE:** {f.cve}")
        if f.notes:
            lines.append(f"- **Notes:** {f.notes}")
        lines.append("")

        # Include request/response snippets if present, capped for size.
        if f.request:
            lines += ["**Request**", "```", json.dumps(f.request, indent=2)[:4000], "```", ""]
        if f.response:
            lines += ["**Response**", "```", json.dumps(f.response, indent=2)[:4000], "```", ""]

    return "\n".join(lines)


def write_report(findings: list[Finding], out_dir: str, program: str):
    # Ensure the output directory exists.
    os.makedirs(out_dir, exist_ok=True)

    # Render the Markdown.
    md = render_markdown(findings, program)
    with open(os.path.join(out_dir, "report.md"), "w") as fh:
        fh.write(md)

    # Also dump findings as JSON for downstream tooling.
    with open(os.path.join(out_dir, "findings.json"), "w") as fh:
        json.dump([f.to_dict() for f in findings], fh, indent=2)

    return os.path.join(out_dir, "report.md")
