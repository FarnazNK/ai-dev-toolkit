"""Command line: promptlib {list,show,lint,eval}."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from promptlib.evals import get_provider, run_all
from promptlib.registry import PromptRegistry


def _cmd_list(reg: PromptRegistry, _args: argparse.Namespace) -> int:
    for pid in reg.ids():
        latest = reg.get(pid)
        print(f"{pid:<32} {latest.version:<8} {latest.status:<10} {latest.description}")
    return 0


def _cmd_show(reg: PromptRegistry, args: argparse.Namespace) -> int:
    p = reg.get(args.id, args.version)
    print(json.dumps(p.model_dump(), indent=2, default=str))
    return 0


def _cmd_lint(reg: PromptRegistry, _args: argparse.Namespace) -> int:
    # Loading the registry already validated schema, ids, semver, variables and duplicates.
    problems = []
    for p in reg.all():
        if not p.changelog or not p.changelog[0].startswith(p.version):
            problems.append(f"{p.id}@{p.version}: first changelog entry must start with version")
        if p.status == "stable" and not p.tags:
            problems.append(f"{p.id}@{p.version}: stable prompts need at least one tag")
    for msg in problems:
        print(f"LINT  {msg}")
    print(f"{len(reg.all())} prompt versions checked, {len(problems)} problem(s).")
    return 1 if problems else 0


def _cmd_eval(reg: PromptRegistry, args: argparse.Namespace) -> int:
    if not 0 <= args.min_pass_rate <= 1:
        print("ERROR min-pass-rate must be between 0 and 1", file=sys.stderr)
        return 1
    if args.provider not in ("mock", "anthropic") and not args.model:
        print("ERROR --model is required for this provider", file=sys.stderr)
        return 1
    args.model = args.model or "claude-sonnet-5-5"
    provider = get_provider(args.provider, args.model)
    try:
        results = run_all(Path(args.evals), reg, provider)
    except FileNotFoundError as exc:
        print(f"ERROR {exc}", file=sys.stderr)
        return 1
    for r in results:
        mark = "PASS" if r.passed else "FAIL"
        print(f"{mark}  {r.prompt_id}@{r.version} :: {r.case}")
        for f in r.failures:
            print(f"        - {f}")
    passed = sum(r.passed for r in results)
    rate = passed / len(results) if results else 0.0
    print(f"\n{passed}/{len(results)} cases passed ({rate:.0%}) with provider={args.provider}")
    if args.report:
        Path(args.report).write_text(
            json.dumps(
                {
                    "provider": args.provider,
                    "model": None if args.provider == "mock" else args.model,
                    "pass_rate": rate,
                    "results": [r.__dict__ | {"passed": r.passed} for r in results],
                },
                indent=2,
            )
        )
    return 0 if results and rate >= args.min_pass_rate else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="promptlib")
    ap.add_argument("--prompts", help="prompt directory (default: bundled library)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="list prompts and their latest version")
    s = sub.add_parser("show", help="print one prompt as JSON")
    s.add_argument("id")
    s.add_argument("--version")
    sub.add_parser("lint", help="validate every prompt file")
    e = sub.add_parser("eval", help="run eval cases")
    e.add_argument("--evals", default="evals")
    e.add_argument(
        "--provider", choices=["mock", "anthropic", "openai", "gemini", "ollama"], default="mock"
    )
    e.add_argument("--model")
    e.add_argument("--min-pass-rate", type=float, default=1.0)
    e.add_argument("--report", help="write a JSON report to this path")
    args = ap.parse_args(argv)

    try:
        reg = PromptRegistry(args.prompts)
    except (ValueError, FileNotFoundError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    return {"list": _cmd_list, "show": _cmd_show, "lint": _cmd_lint, "eval": _cmd_eval}[args.cmd](
        reg, args
    )


if __name__ == "__main__":
    sys.exit(main())
