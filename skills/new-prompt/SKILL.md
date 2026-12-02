---
name: new-prompt
description: Add or update a versioned prompt in a promptlib library, with eval cases. Use when asked to create a prompt, change a prompt's wording, or bump a prompt version.
---

# Add or change a prompt

Prompts are code: versioned, validated and tested. Never edit a released version in place.

## New prompt

1. Pick an id like `area/name` (lowercase, underscores). Create
   `prompts/<area>/<name>.v1.0.0.yaml` with: `id`, `version`, `status`, `description`, `owner`,
   `tags`, `model_hints`, `variables` (each with a description), `system`, `user`, `changelog`.
2. Delimit untrusted input with XML-style tags (`<documents>`, `<diff>`) and tell the model to treat
   it as data.
3. Create `evals/<area>/<name>.yaml` with at least: one happy-path case, one edge case, and one
   adversarial case (injection, empty input, or off-topic). Give each a `mock_output` and assertions.
4. Run `promptlib --prompts prompts lint` and `promptlib --prompts prompts eval`. Both must pass.

## Changing an existing prompt

1. Copy the latest file to a new version: patch for wording fixes, minor for new behaviour or
   optional variables, major for new required variables or a changed output format.
2. Add a changelog entry at the top that starts with the new version and says *why*.
3. If the old version should no longer be the default, set its `status: deprecated`.
4. Add an eval case that captures the problem the change fixes, then run lint and evals.
   If `ANTHROPIC_API_KEY` is set, also run `promptlib eval --provider anthropic` and report the pass rate
   for old vs new version.
