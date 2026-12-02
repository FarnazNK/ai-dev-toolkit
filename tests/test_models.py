import pytest
from jinja2.exceptions import SecurityError
from pydantic import ValidationError

from promptlib import Prompt

BASE = {
    "id": "test/hello",
    "version": "1.0.0",
    "description": "d",
    "owner": "me",
    "variables": [{"name": "name", "description": "who"}],
    "user": "Hello {{ name }}",
}


def make(**overrides) -> Prompt:
    return Prompt.model_validate(BASE | overrides)


def test_render_basic():
    r = make().render(name="Farnaz")
    assert r.user == "Hello Farnaz"
    assert r.to_messages() == [{"role": "user", "content": "Hello Farnaz"}]


def test_missing_required_variable():
    with pytest.raises(ValueError, match="missing required"):
        make().render()


def test_unknown_variable_rejected():
    with pytest.raises(ValueError, match="unknown variables"):
        make().render(name="x", extra=1)


def test_optional_default_is_used():
    p = make(variables=[{"name": "name", "description": "", "required": False, "default": "world"}])
    assert p.render().user == "Hello world"


@pytest.mark.parametrize(
    "overrides, msg",
    [
        ({"user": "Hello {{ nme }}"}, "undeclared"),
        ({"user": "Hello"}, "never used"),
        ({"version": "1.0"}, "semver"),
        ({"id": "Bad ID"}, "lowercase"),
        ({"user": "Hello {{ name "}, "syntax"),
    ],
)
def test_validation_errors(overrides, msg):
    with pytest.raises(ValidationError, match=msg):
        make(**overrides)


def test_sandbox_blocks_attribute_escape():
    p = make(user="{{ name.__class__.__mro__ }}")
    with pytest.raises(SecurityError):
        p.render(name="x")
