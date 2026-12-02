---
description: Draft a pull request description for the current branch
---

Write a pull request description for the current branch.

1. Run `git log --oneline origin/main..HEAD` and `git diff origin/main...HEAD --stat`, then read the full diff.
2. Write Markdown with these sections: **What changed**, **Why**, **How to test**, **Risks**.
   Name specific files and functions. No marketing language.
3. If `gh` is available and a PR exists for this branch, ask before updating it with `gh pr edit --body-file`.
   Otherwise print the description.

$ARGUMENTS
