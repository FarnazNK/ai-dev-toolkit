"""Turn a diff into a Markdown PR review comment using the dev/code_review prompt.

python -m promptlib.review pr.diff --model claude-sonnet-5-5 > review.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from promptlib.registry import load_prompt

SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}


def parse_findings(raw: str) -> list[dict[str, Any]]:
    """Extract the findings list, tolerating code fences around the JSON."""
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError("model did not return JSON")
    findings = json.loads(match.group(0)).get("findings", [])
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(findings, key=lambda f: order.get(f.get("severity", "low"), 3))


def to_markdown(findings: list[dict[str, Any]], prompt_ref: str, truncated: bool) -> str:
    lines = ["### 🤖 AI code review", ""]
    if not findings:
        lines.append("No issues found in this diff.")
    else:
        lines += ["| | Location | Category | Issue | Suggested fix |", "|---|---|---|---|---|"]
        for f in findings:
            icon = SEVERITY_ICON.get(f.get("severity", ""), "⚪")
            loc = f"`{f.get('file', '?')}:{f.get('line', '?')}`"
            cells = [f.get("category", ""), f.get("issue", ""), f.get("fix", "")]
            cells = [str(c).replace("|", "\\|").replace("\n", " ") for c in cells]
            lines.append(f"| {icon} | {loc} | " + " | ".join(cells) + " |")
    if truncated:
        lines += ["", "_Diff was truncated; only the first part was reviewed._"]
    lines += ["", f"<sub>prompt `{prompt_ref}` · advisory only, verify before acting</sub>"]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("diff_file")
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--language", default="python")
    ap.add_argument("--max-chars", type=int, default=60000)
    args = ap.parse_args(argv)

    diff = Path(args.diff_file).read_text(encoding="utf-8", errors="replace")
    if not diff.strip():
        print("### 🤖 AI code review\n\nEmpty diff, nothing to review.")
        return 0
    truncated = len(diff) > args.max_chars
    diff = diff[: args.max_chars]

    from promptlib.evals import anthropic_provider

    prompt = load_prompt("dev/code_review")
    rendered = prompt.render(diff=diff, language=args.language)
    raw = anthropic_provider(args.model)(rendered, {})
    try:
        findings = parse_findings(raw)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"### 🤖 AI code review\n\nCould not parse model output ({e}).")
        return 0
    print(to_markdown(findings, f"{prompt.id}@{prompt.version}", truncated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
