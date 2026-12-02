---
name: code-review
description: Review the current branch's changes for bugs, security issues and missing tests before opening a PR. Use when asked to review code, check a diff, or "look over my changes".
---

# Code review

Review only what changed, and report only real problems.

## Steps

1. Find the diff. Prefer `git diff origin/main...HEAD`; fall back to `git diff HEAD` for uncommitted work.
   If the diff is empty, say so and stop.
2. Read each changed file in full around the changed lines, so findings account for surrounding code.
3. Check, in this order:
   - **Correctness**: off-by-one, wrong conditions, unhandled `None`, broken error paths, race conditions in async code.
   - **Security**: SQL built from strings, missing authz checks on new endpoints, secrets in code,
     unvalidated input reaching the shell, filesystem or an LLM prompt, unsafe deserialization.
   - **Tests**: new behaviour without a test; changed behaviour with a stale test.
   - **Performance**: N+1 queries, blocking I/O inside `async def`, unbounded loops over user input.
4. Verify each finding before reporting it: re-read the code, and run the relevant test or a quick
   script when that settles the question. Drop anything you can't confirm.

## Output

A table ranked by severity:

| Severity | Location | Issue | Fix |
|---|---|---|---|

Then one line on overall risk. If nothing survived verification, say "No issues found" and do not pad.
Skip style nits a linter would catch.
