"""ToolRegistry behavior."""

from __future__ import annotations

import pytest
from pydantic import BaseModel

from pyclaude.tools.base import Tool, ToolResult
from pyclaude.tools.registry import ToolRegistry


class _Args(BaseModel):
    pass


class _NamedTool(Tool):
    description = "test tool"
    input_model = _Args

    def __init__(self, name: str) -> None:
        self.name = name

    async def call(self, args, ctx):  # type: ignore[override]
        return ToolResult(output=self.name)


def test_register_and_get():
    reg = ToolRegistry()
    a, b = _NamedTool("A"), _NamedTool("B")
    reg.register(a)
    reg.register(b)

    assert reg.get("A") is a
    assert reg.get("B") is b
    assert reg.get("missing") is None


def test_constructor_accepts_iterable():
    a, b = _NamedTool("A"), _NamedTool("B")
    reg = ToolRegistry([a, b])
    assert reg.names() == ["A", "B"]


def test_duplicate_name_raises():
    reg = ToolRegistry([_NamedTool("Dup")])
    with pytest.raises(ValueError, match="already registered"):
        reg.register(_NamedTool("Dup"))


def test_empty_name_raises():
    with pytest.raises(ValueError, match="name is empty"):
        ToolRegistry([_NamedTool("")])


def test_iter_preserves_insertion_order():
    names = ["First", "Second", "Third"]
    reg = ToolRegistry(_NamedTool(n) for n in names)
    assert [t.name for t in reg] == names


def test_contains_and_len():
    reg = ToolRegistry([_NamedTool("X")])
    assert "X" in reg
    assert "Y" not in reg
    # Non-string is_in is False, not a TypeError
    assert (123 in reg) is False  # type: ignore[operator]
    assert len(reg) == 1


def test_schemas_returns_one_per_tool():
    reg = ToolRegistry([_NamedTool("A"), _NamedTool("B")])
    schemas = reg.schemas()
    assert [s.name for s in schemas] == ["A", "B"]
    assert all(s.description == "test tool" for s in schemas)
