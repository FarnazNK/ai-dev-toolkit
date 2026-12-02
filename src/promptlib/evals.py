"""Minimal eval harness: run test cases against a prompt and check assertions.

Eval files live in evals/<prompt-id>.yaml, e.g. evals/rag/answer_with_citations.yaml:

    prompt: rag/answer_with_citations
    version: 1.1.0            # optional; defaults to latest
    cases:
      - name: cites its source
        vars: {question: ..., documents: [...]}
        mock_output: "Paris is the capital [d1]."   # used by the offline 'mock' provider
        assert:
          - type: regex
            value: "\\[d1\\]"

Providers:
  mock       -> returns each case's mock_output. Runs in CI with no API key; verifies
                that prompts render and that assertions are wired correctly.
  anthropic  -> calls the Claude API (needs ANTHROPIC_API_KEY and `pip install .[anthropic]`).
"""

from __future__ import annotations

import json
import os
import re
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from promptlib.models import RenderedPrompt
from promptlib.registry import PromptRegistry

Provider = Callable[[RenderedPrompt, dict[str, Any]], str]


# ---------------------------------------------------------------- assertions
def _check(assertion: dict[str, Any], output: str, rendered: RenderedPrompt) -> str | None:
    """Return None if the assertion passes, else a failure message."""
    kind, value = assertion["type"], assertion.get("value")
    if kind == "contains":
        return None if value in output else f"output does not contain {value!r}"
    if kind == "not_contains":
        return None if value not in output else f"output unexpectedly contains {value!r}"
    if kind == "equals":
        return None if output.strip() == str(value).strip() else f"output != {value!r}"
    if kind == "regex":
        return None if re.search(value, output) else f"output does not match /{value}/"
    if kind == "max_chars":
        return None if len(output) <= int(value) else f"output is {len(output)} chars > {value}"
    if kind in ("json_valid", "json_has_keys", "json_field_equals"):
        try:
            parsed = json.loads(output)
        except json.JSONDecodeError as e:
            return f"output is not valid JSON: {e}"
        if kind == "json_valid":
            return None
        if not isinstance(parsed, dict):
            return f"output is not a JSON object (got {type(parsed).__name__})"
        if kind == "json_has_keys":
            missing = [k for k in value if k not in parsed]
            return f"JSON missing keys {missing}" if missing else None
        key, expected = value["key"], value["value"]
        if key not in parsed:
            return f"JSON missing key {key!r}"
        got = parsed[key]
        return None if got == expected else f"{key}={got!r}, want {expected!r}"
    if kind == "rendered_contains":
        text = (rendered.system or "") + "\n" + rendered.user
        return None if value in text else f"rendered prompt does not contain {value!r}"
    raise ValueError(f"unknown assertion type {kind!r}")


# ---------------------------------------------------------------- providers
def mock_provider(_rendered: RenderedPrompt, case: dict[str, Any]) -> str:
    if "mock_output" not in case:
        raise ValueError(f"case {case.get('name')!r} has no mock_output for the mock provider")
    return case["mock_output"]


def anthropic_provider(model: str) -> Provider:
    try:
        import anthropic
    except ImportError as e:  # pragma: no cover
        raise SystemExit("install the extra: pip install '.[anthropic]'") from e
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

    def _call(rendered: RenderedPrompt, _case: dict[str, Any]) -> str:
        hints = rendered.model_hints
        resp = client.messages.create(
            model=model,
            max_tokens=int(hints.get("max_tokens", 1024)),
            temperature=float(hints.get("temperature", 0.0)),
            system=rendered.system or "",
            messages=[{"role": "user", "content": rendered.user}],
        )
        return "".join(b.text for b in resp.content if b.type == "text")

    return _call


def openai_provider(model: str, *, local: bool = False) -> Provider:
    """OpenAI or a local Ollama OpenAI-compatible endpoint."""
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise SystemExit("install the extra: pip install '.[openai]'") from exc
    client = (
        OpenAI(base_url="http://localhost:11434/v1", api_key="ollama")
        if local
        else OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    )

    def _call(rendered: RenderedPrompt, _case: dict[str, Any]) -> str:
        messages = [{"role": "user", "content": rendered.user}]
        if rendered.system:
            messages.insert(0, {"role": "system", "content": rendered.system})
        response = client.chat.completions.create(model=model, messages=messages)
        return response.choices[0].message.content or ""

    return _call


def gemini_provider(model: str) -> Provider:
    try:
        from google import genai
        from google.genai import types
    except ImportError as exc:
        raise SystemExit("install the extra: pip install '.[gemini]'") from exc
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

    def _call(rendered: RenderedPrompt, _case: dict[str, Any]) -> str:
        response = client.models.generate_content(
            model=model,
            contents=rendered.user,
            config=types.GenerateContentConfig(
                system_instruction=rendered.system,
                max_output_tokens=int(rendered.model_hints.get("max_tokens", 1024)),
                temperature=float(rendered.model_hints.get("temperature", 0.0)),
            ),
        )
        return response.text or ""

    return _call


def get_provider(name: str, model: str) -> Provider:
    if name == "mock":
        return mock_provider
    if name == "anthropic":
        return anthropic_provider(model)
    if name == "openai":
        return openai_provider(model)
    if name == "ollama":
        return openai_provider(model, local=True)
    if name == "gemini":
        return gemini_provider(model)
    raise ValueError(f"unknown provider: {name}")


# ---------------------------------------------------------------- runner
@dataclass
class CaseResult:
    prompt_id: str
    version: str
    case: str
    failures: list[str] = field(default_factory=list)
    latency_ms: float | None = None

    @property
    def passed(self) -> bool:
        return not self.failures


def run_eval_file(path: Path, registry: PromptRegistry, provider: Provider) -> list[CaseResult]:
    spec = yaml.safe_load(path.read_text(encoding="utf-8"))
    prompt = registry.get(spec["prompt"], spec.get("version"))
    results = []
    for case in spec["cases"]:
        res = CaseResult(prompt.id, prompt.version, case["name"])
        try:
            rendered = prompt.render(**case.get("vars", {}))
            started = time.perf_counter()
            try:
                output = provider(rendered, case)
            finally:
                res.latency_ms = round((time.perf_counter() - started) * 1000, 3)
            for a in case.get("assert", []):
                if (msg := _check(a, output, rendered)) is not None:
                    res.failures.append(msg)
        except Exception as e:  # a crash is a failure, not an abort
            res.failures.append(f"{type(e).__name__}: {e}")
        results.append(res)
    return results


def run_all(eval_dir: Path, registry: PromptRegistry, provider: Provider) -> list[CaseResult]:
    results: list[CaseResult] = []
    if not eval_dir.is_dir():
        raise FileNotFoundError(f"evaluation directory not found: {eval_dir}")
    for path in sorted(eval_dir.rglob("*.yaml")):
        results.extend(run_eval_file(path, registry, provider))
    return results
