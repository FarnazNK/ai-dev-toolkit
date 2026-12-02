# Changelog

All notable changes to this project. Versions follow [semver](https://semver.org).

## 1.0.0

### Security
- Reusable workflows pass every input and PR event field to the shell through quoted environment
  variables, validate them against allow-list patterns, and no longer persist the checkout token.
- Workflows install `promptlib` from the `v1` release tag by default instead of `main`.

### Added
- `Finding` / `ParsedReview` Pydantic models: AI review output is schema-validated; malformed
  findings are dropped and reported in the PR comment.
- `tests/test_evals.py`: pass and fail cases for every assertion type, runner error handling,
  version pinning, and an eval-coverage check.
- `release.yml`: tag-driven release with version check, wheel smoke test, GitHub Release, and
  major-tag update. Dependabot for actions and pip.
- `workflow_dispatch` trigger on CI.

### Fixed
- `json_has_keys` and `json_field_equals` assertions now fail cleanly when the model returns a JSON
  array or scalar instead of an object (previously a crash or a false pass).

## 0.1.0

- Initial prompt library, eval harness, reusable workflows, and Claude Code plugin.
