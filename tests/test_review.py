import json

import pytest

from promptlib.review import Finding, ParsedReview, parse_findings, to_markdown

RAW = """```json
{"findings": [
  {"file": "a.py", "line": 3, "severity": "low", "category": "tests",
   "issue": "no test", "fix": "add"},
  {"file": "b.py", "line": 9, "severity": "high", "category": "security",
   "issue": "x | y", "fix": "z"}
]}
```"""


def test_parse_tolerates_code_fences_and_sorts_by_severity():
    review = parse_findings(RAW)
    assert [f.severity for f in review.findings] == ["high", "low"]
    assert review.rejected == 0


@pytest.mark.parametrize("raw", ["looks good to me!", '{"comments": []}', '{"findings": "none"}'])
def test_parse_rejects_missing_or_wrong_shape(raw):
    with pytest.raises(ValueError):
        parse_findings(raw)


@pytest.mark.parametrize(
    "bad",
    [
        {"file": "a.py", "line": 1, "severity": "critical", "category": "bug", "issue": "x"},
        {"file": "a.py", "line": 1, "severity": "high", "category": "style", "issue": "x"},
        {"file": "", "line": 1, "severity": "high", "category": "bug", "issue": "x"},
        {"file": "a.py", "line": 0, "severity": "high", "category": "bug", "issue": "x"},
        {"file": "a.py", "line": "ten", "severity": "high", "category": "bug", "issue": "x"},
        {"file": "a.py", "severity": "high", "category": "bug"},
        "not an object",
    ],
)
def test_invalid_findings_are_dropped_and_counted(bad):
    good = {"file": "ok.py", "line": 2, "severity": "medium", "category": "bug", "issue": "y"}
    review = parse_findings(json.dumps({"findings": [bad, good]}))
    assert [f.file for f in review.findings] == ["ok.py"]
    assert review.rejected == 1


def test_line_is_optional_and_extra_keys_ignored():
    f = Finding.model_validate(
        {"file": "a.py", "severity": "low", "category": "tests", "issue": "x", "confidence": 0.4}
    )
    assert f.line is None


def test_markdown_escapes_pipes_and_marks_truncation():
    md = to_markdown(parse_findings(RAW), "dev/code_review@1.0.0", truncated=True)
    assert "x \\| y" in md
    assert "`b.py:9`" in md
    assert "truncated" in md
    assert md.index("b.py") < md.index("a.py")


def test_markdown_reports_rejected_findings():
    md = to_markdown(ParsedReview(findings=[], rejected=2), "p@1.0.0", truncated=False)
    assert "No issues found" in md
    assert "2 malformed finding(s)" in md
