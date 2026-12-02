"""Turn a diff into a Markdown PR review comment using the dev/code_review prompt.

python -m promptlib.review pr.diff --model claude-sonnet-5-5 > review.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from promptlib.registry import load_prompt

SEVERITY_ICON = {"high": "🔴", "medium": "🟠", "low": "🟡"}
SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


class Finding(BaseModel):
    """One review finding. Mirrors the output schema in prompts/dev/code_review."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    file: str = Field(min_length=1)
    line: int | None = Field(default=None, ge=1)
    severity: Literal["high", "medium", "low"]
    category: Literal["bug", "security", "performance", "tests"]
    issue: str = Field(min_length=1, max_length=2000)
    fix: str = Field(default="", max_length=2000)


class ParsedReview(BaseModel):
    findings: list[Finding]
    rejected: int = 0  # findings the model returned that failed validation


def parse_findings(raw: str) -> ParsedReview:
    """Extract and validate findings, tolerating code fences around the JSON.

    Raises ValueError if there is no JSON object or no `findings` list. Individual
    findings that fail validation are dropped and counted, so one malformed item
    does not discard an otherwise useful review.
    """
    match = re.search(r"\{.*\}", raw, re.DOTALL)
    if not match:
        raise ValueError("model did not return JSON")
    data = json.loads(match.group(0))
    items = data.get("findings") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError("JSON has no 'findings' list")
    valid: list[Finding] = []
    rejected = 0
    for item in items:
        try:
            valid.append(Finding.model_validate(item))
        except ValidationError:
            rejected += 1
    valid.sort(key=lambda f: SEVERITY_ORDER[f.severity])
    return ParsedReview(findings=valid, rejected=rejected)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def to_markdown(review: ParsedReview, prompt_ref: str, truncated: bool) -> str:
    lines = ["### 🤖 AI code review", ""]
    if not review.findings:
        lines.append("No issues found in this diff.")
    else:
        lines += ["| | Location | Category | Issue | Suggested fix |", "|---|---|---|---|---|"]
        for f in review.findings:
            loc = f"`{_cell(f.file)}:{f.line if f.line is not None else '?'}`"
            cells = " | ".join(_cell(c) for c in (f.category, f.issue, f.fix))
            lines.append(f"| {SEVERITY_ICON[f.severity]} | {loc} | {cells} |")
    if review.rejected:
        lines += ["", f"_{review.rejected} malformed finding(s) from the model were discarded._"]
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
        review = parse_findings(raw)
    except ValueError as e:  # includes json.JSONDecodeError
        print(f"### 🤖 AI code review\n\nCould not parse model output ({e}).")
        return 0
    print(to_markdown(review, f"{prompt.id}@{prompt.version}", truncated))
    return 0


if __name__ == "__main__":
    sys.exit(main())
