"""Discovers prompt YAML files and serves them by id and version."""

from __future__ import annotations

from functools import lru_cache
from importlib import resources
from pathlib import Path

import yaml

from promptlib.models import Prompt


class PromptNotFoundError(KeyError):
    pass


def _default_root() -> Path:
    # Installed wheel: prompts are bundled inside the package.
    bundled = resources.files("promptlib") / "prompts"
    if bundled.is_dir():
        return Path(str(bundled))
    # Source checkout: prompts/ sits at the repo root.
    return Path(__file__).resolve().parents[2] / "prompts"


def _version_key(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


class PromptRegistry:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = Path(root) if root else _default_root()
        self._prompts: dict[str, dict[str, Prompt]] = {}
        self._load()

    def _load(self) -> None:
        if not self.root.is_dir():
            raise FileNotFoundError(f"prompt directory not found: {self.root}")
        for path in sorted(self.root.rglob("*.yaml")):
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
            try:
                prompt = Prompt.model_validate(data)
            except Exception as e:  # re-raise with the file path for easy debugging
                raise ValueError(f"invalid prompt file {path}: {e}") from e
            versions = self._prompts.setdefault(prompt.id, {})
            if prompt.version in versions:
                raise ValueError(f"duplicate prompt {prompt.id}@{prompt.version} in {path}")
            versions[prompt.version] = prompt

    def ids(self) -> list[str]:
        return sorted(self._prompts)

    def versions(self, prompt_id: str) -> list[str]:
        if prompt_id not in self._prompts:
            raise PromptNotFoundError(prompt_id)
        return sorted(self._prompts[prompt_id], key=_version_key)

    def get(self, prompt_id: str, version: str | None = None) -> Prompt:
        """Return a specific version, or the latest non-deprecated one."""
        if prompt_id not in self._prompts:
            raise PromptNotFoundError(f"unknown prompt {prompt_id!r}; known: {self.ids()}")
        versions = self._prompts[prompt_id]
        if version is not None:
            if version not in versions:
                raise PromptNotFoundError(f"{prompt_id}@{version} not found; have {list(versions)}")
            return versions[version]
        live = [p for p in versions.values() if p.status != "deprecated"] or list(versions.values())
        return max(live, key=lambda p: _version_key(p.version))

    def all(self) -> list[Prompt]:
        return [p for vs in self._prompts.values() for p in vs.values()]


@lru_cache(maxsize=1)
def _default_registry() -> PromptRegistry:
    return PromptRegistry()


def load_prompt(prompt_id: str, version: str | None = None) -> Prompt:
    """Convenience accessor using the bundled prompt library."""
    return _default_registry().get(prompt_id, version)
