import pytest

from promptlib.review import parse_findings, to_markdown

RAW = """```json
{"findings": [
  {"file": "a.py", "line": 3, "severity": "low", "category": "tests",
   "issue": "no test", "fix": "add"},
  {"file": "b.py", "line": 9, "severity": "high", "category": "security",
   "issue": "x | y", "fix": "z"}
]}
```"""


def test_parse_tolerates_code_fences_and_sorts_by_severity():
    findings = parse_findings(RAW)
    assert [f["severity"] for f in findings] == ["high", "low"]


def test_parse_rejects_non_json():
    with pytest.raises(ValueError):
        parse_findings("looks good to me!")


def test_markdown_escapes_pipes_and_marks_truncation():
    md = to_markdown(parse_findings(RAW), "dev/code_review@1.0.0", truncated=True)
    assert "x \\| y" in md
    assert "`b.py:9`" in md
    assert "truncated" in md
    assert md.index("b.py") < md.index("a.py")


def test_markdown_no_findings():
    assert "No issues found" in to_markdown([], "p@1.0.0", truncated=False)
