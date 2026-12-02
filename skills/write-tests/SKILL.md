---
name: write-tests
description: Write pytest tests for a module or function, covering happy path, edge cases and failure modes, then run them. Use when asked to add tests, improve coverage, or test a specific file.
---

# Write tests

## Steps

1. Read the target code and any existing tests for it. Match the project's existing test style,
   fixtures and directory layout (look for `conftest.py`).
2. List the behaviours to cover before writing anything:
   - happy path
   - boundary values (empty, zero, max, unicode, very long input)
   - invalid input and the exact error raised
   - external failures (network timeout, DB error) via mocks
3. Write the tests. Use `pytest.mark.parametrize` for tables of cases. Mock I/O at the boundary
   (HTTP client, DB session), not internal functions. For FastAPI use `TestClient` or `httpx.AsyncClient`.
4. Run them: `pytest path/to/test_file.py -q`. Fix failures caused by the tests themselves.
   If a test reveals a real bug in the code, keep the test, mark it `xfail(strict=True, reason=...)`,
   and report the bug rather than silently changing production code.
5. If `pytest-cov` is installed, report coverage of the target module before and after.

## Output

The test file path, how many tests were added, the pass/fail result, and any bugs found.
