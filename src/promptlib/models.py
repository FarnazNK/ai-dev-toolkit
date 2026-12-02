"""Data models for prompts. A prompt file is validated against `Prompt` on load."""

from __future__ import annotations

import re
from typing import Any, Literal

from jinja2 import StrictUndefined, TemplateSyntaxError, meta
from jinja2.sandbox import SandboxedEnvironment
from pydantic import BaseModel, Field, field_validator, model_validator

_ENV = SandboxedEnvironment(undefined=StrictUndefined, trim_blocks=True, lstrip_blocks=True)
_ID_RE = re.compile(r"^[a-z0-9_]+(/[a-z0-9_]+)*$")
_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+$")


class PromptVariable(BaseModel):
    name: str
    description: str
    required: bool = True
    default: Any = None


class RenderedPrompt(BaseModel):
    """What you actually send to a model."""

    id: str
    version: str
    system: str | None
    user: str
    model_hints: dict[str, Any] = Field(default_factory=dict)

    def to_messages(self) -> list[dict[str, str]]:
        """OpenAI-style message list (system message included if present)."""
        msgs = []
        if self.system:
            msgs.append({"role": "system", "content": self.system})
        msgs.append({"role": "user", "content": self.user})
        return msgs


class Prompt(BaseModel):
    id: str
    version: str
    description: str
    owner: str
    status: Literal["draft", "stable", "deprecated"] = "stable"
    tags: list[str] = Field(default_factory=list)
    model_hints: dict[str, Any] = Field(default_factory=dict)
    variables: list[PromptVariable] = Field(default_factory=list)
    system: str | None = None
    user: str
    changelog: list[str] = Field(default_factory=list)

    @field_validator("id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        if not _ID_RE.match(v):
            raise ValueError(f"id must be lowercase path-like (e.g. 'rag/answer'), got {v!r}")
        return v

    @field_validator("version")
    @classmethod
    def _check_version(cls, v: str) -> str:
        if not _SEMVER_RE.match(v):
            raise ValueError(f"version must be semver X.Y.Z, got {v!r}")
        return v

    @model_validator(mode="after")
    def _check_template_variables(self) -> Prompt:
        """Every variable used in the template must be declared, and vice versa."""
        used: set[str] = set()
        for part in (self.system, self.user):
            if part is None:
                continue
            try:
                used |= meta.find_undeclared_variables(_ENV.parse(part))
            except TemplateSyntaxError as e:
                raise ValueError(f"template syntax error in {self.id}: {e}") from e
        declared = {v.name for v in self.variables}
        if missing := used - declared:
            raise ValueError(f"{self.id}: template uses undeclared variables {sorted(missing)}")
        if unused := declared - used:
            raise ValueError(f"{self.id}: declared variables never used {sorted(unused)}")
        return self

    def render(self, **kwargs: Any) -> RenderedPrompt:
        values: dict[str, Any] = {}
        for var in self.variables:
            if var.name in kwargs:
                values[var.name] = kwargs[var.name]
            elif var.required:
                raise ValueError(f"{self.id}: missing required variable {var.name!r}")
            else:
                values[var.name] = var.default
        if extra := set(kwargs) - set(values):
            raise ValueError(f"{self.id}: unknown variables {sorted(extra)}")
        system = _ENV.from_string(self.system).render(**values).strip() if self.system else None
        user = _ENV.from_string(self.user).render(**values).strip()
        return RenderedPrompt(
            id=self.id,
            version=self.version,
            system=system,
            user=user,
            model_hints=self.model_hints,
        )
