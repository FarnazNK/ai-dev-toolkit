from pathlib import Path

import pytest
import yaml

from promptlib import PromptRegistry, RenderedPrompt
from promptlib.evals import _check, mock_provider, run_all, run_eval_file

REPO = Path(__file__).resolve().parents[1]
RENDERED = RenderedPrompt(id="t/x", version="1.0.0", system="sys <tag>", user="hello")


@pytest.fixture(scope="module")
def reg() -> PromptRegistry:
    return PromptRegistry(REPO / "prompts")


# ------------------------------------------------------------- assertion types
@pytest.mark.parametrize(
    "assertion, output",
    [
        ({"type": "contains", "value": "cat"}, "a cat sat"),
        ({"type": "not_contains", "value": "dog"}, "a cat sat"),
        ({"type": "equals", "value": "yes"}, "  yes\n"),
        ({"type": "regex", "value": r"\[d\d\]"}, "fact [d1]."),
        ({"type": "max_chars", "value": 5}, "12345"),
        ({"type": "json_valid"}, '{"a": 1}'),
        ({"type": "json_has_keys", "value": ["a", "b"]}, '{"a": 1, "b": 2}'),
        ({"type": "json_field_equals", "value": {"key": "a", "value": True}}, '{"a": true}'),
        ({"type": "rendered_contains", "value": "<tag>"}, "irrelevant"),
    ],
)
def test_assertion_passes(assertion, output):
    assert _check(assertion, output, RENDERED) is None


@pytest.mark.parametrize(
    "assertion, output, msg",
    [
        ({"type": "contains", "value": "dog"}, "a cat", "does not contain"),
        ({"type": "not_contains", "value": "cat"}, "a cat", "unexpectedly contains"),
        ({"type": "equals", "value": "yes"}, "no", "!="),
        ({"type": "regex", "value": r"\[d1\]"}, "no cite", "does not match"),
        ({"type": "max_chars", "value": 3}, "12345", "5 chars > 3"),
        ({"type": "json_valid"}, "{oops", "not valid JSON"),
        ({"type": "json_has_keys", "value": ["a", "z"]}, '{"a": 1}', "missing keys ['z']"),
        ({"type": "json_field_equals", "value": {"key": "a", "value": True}}, '{"a": false}', "a="),
        ({"type": "json_has_keys", "value": ["a"]}, '["a"]', "not a JSON object"),
        ({"type": "json_field_equals", "value": {"key": "a", "value": 1}}, "[]", "not a JSON"),
        ({"type": "rendered_contains", "value": "absent"}, "x", "rendered prompt"),
    ],
)
def test_assertion_fails_with_message(assertion, output, msg):
    result = _check(assertion, output, RENDERED)
    assert result is not None and msg in result


def test_unknown_assertion_type_raises():
    with pytest.raises(ValueError, match="unknown assertion"):
        _check({"type": "sentiment"}, "x", RENDERED)


# ------------------------------------------------------------- runner
def _write(tmp_path: Path, spec: dict) -> Path:
    path = tmp_path / "case.yaml"
    path.write_text(yaml.safe_dump(spec))
    return path


def test_failures_are_reported_not_raised(tmp_path, reg):
    spec = {
        "prompt": "rag/query_rewrite",
        "cases": [
            {
                "name": "wrong answer",
                "vars": {"history": [], "question": "q"},
                "mock_output": "nope",
                "assert": [{"type": "contains", "value": "yes"}],
            },
            {"name": "missing var", "vars": {"history": []}, "mock_output": "x", "assert": []},
            {"name": "no mock output", "vars": {"history": [], "question": "q"}, "assert": []},
        ],
    }
    results = run_eval_file(_write(tmp_path, spec), reg, mock_provider)
    assert [r.passed for r in results] == [False, False, False]
    assert "does not contain" in results[0].failures[0]
    assert "missing required variable" in results[1].failures[0]
    assert "no mock_output" in results[2].failures[0]


def test_provider_exception_becomes_failure(tmp_path, reg):
    def boom(_rendered, _case):
        raise TimeoutError("API timed out")

    spec = {
        "prompt": "rag/query_rewrite",
        "cases": [{"name": "c", "vars": {"history": [], "question": "q"}, "assert": []}],
    }
    [result] = run_eval_file(_write(tmp_path, spec), reg, boom)
    assert result.failures == ["TimeoutError: API timed out"]


def test_eval_file_can_pin_a_prompt_version(tmp_path, reg):
    spec = {
        "prompt": "rag/answer_with_citations",
        "version": "1.0.0",
        "cases": [
            {
                "name": "old version has no abstain rule",
                "vars": {"question": "q", "documents": []},
                "mock_output": "x",
                "assert": [{"type": "rendered_contains", "value": "Answer using the documents"}],
            }
        ],
    }
    [result] = run_eval_file(_write(tmp_path, spec), reg, mock_provider)
    assert result.version == "1.0.0" and result.passed


def test_every_prompt_has_an_eval_file(reg):
    covered = {yaml.safe_load(p.read_text())["prompt"] for p in (REPO / "evals").rglob("*.yaml")}
    stable = {p.id for p in reg.all() if p.status == "stable"}
    missing = stable - covered
    assert not missing, f"no evals for {sorted(missing)}"


def test_bundled_evals_all_pass_offline(reg):
    results = run_all(REPO / "evals", reg, mock_provider)
    assert results and all(r.passed for r in results), [r for r in results if not r.passed]


def test_missing_json_field_is_not_null():
    assertion = {"type": "json_field_equals", "value": {"key": "a", "value": None}}
    assert _check(assertion, "{}", RENDERED) is not None
    assert _check(assertion, '{"a": null}', RENDERED) is None


def test_missing_eval_directory(tmp_path, reg):
    with pytest.raises(FileNotFoundError):
        run_all(tmp_path / "missing", reg, mock_provider)


def test_provider_latency_is_recorded(reg):
    results = run_all(REPO / "evals", reg, mock_provider)
    assert results
    assert all(r.latency_ms is not None and r.latency_ms >= 0 for r in results)
