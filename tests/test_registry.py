from pathlib import Path

import pytest

from promptlib import PromptNotFoundError, PromptRegistry, load_prompt
from promptlib.cli import main

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def reg() -> PromptRegistry:
    return PromptRegistry(REPO / "prompts")


def test_every_prompt_file_loads(reg):
    assert len(reg.all()) == len(list((REPO / "prompts").rglob("*.yaml")))


def test_latest_skips_deprecated(reg):
    assert reg.get("rag/answer_with_citations").version == "1.1.0"


def test_specific_version_is_pinnable(reg):
    assert reg.get("rag/answer_with_citations", "1.0.0").status == "deprecated"


def test_versions_sorted_semantically(reg):
    assert reg.versions("rag/answer_with_citations") == ["1.0.0", "1.1.0"]


def test_unknown_prompt_raises(reg):
    with pytest.raises(PromptNotFoundError):
        reg.get("nope/missing")


def test_load_prompt_uses_bundled_library():
    assert load_prompt("dev/code_review").id == "dev/code_review"


def test_duplicate_version_rejected(tmp_path):
    src = (REPO / "prompts/rag/query_rewrite.v1.0.0.yaml").read_text()
    (tmp_path / "a.yaml").write_text(src)
    (tmp_path / "b.yaml").write_text(src)
    with pytest.raises(ValueError, match="duplicate"):
        PromptRegistry(tmp_path)


def test_cli_lint_passes():
    assert main(["--prompts", str(REPO / "prompts"), "lint"]) == 0


def test_cli_mock_eval_passes():
    assert main(["--prompts", str(REPO / "prompts"), "eval", "--evals", str(REPO / "evals")]) == 0


def test_versions_are_consistent():
    import json
    import re

    import promptlib

    pyproject = re.search(r'^version = "(.+?)"', (REPO / "pyproject.toml").read_text(), re.M)[1]
    plugin = json.loads((REPO / ".claude-plugin/plugin.json").read_text())["version"]
    assert promptlib.__version__ == pyproject == plugin
