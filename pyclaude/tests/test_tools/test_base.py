"""Tool framework — base types."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import BaseModel

from pyclaude.tools.base import Tool, ToolContext, ToolError, ToolResult


class _Args(BaseModel):
    x: int


class _StubTool(Tool):
    name = "Stub"
    description = "test stub"
    input_model = _Args

    async def call(self, args, ctx):  # type: ignore[override]
        return ToolResult(output=f"got {args.x}")


def test_tool_result_default_is_not_error():
    r = ToolResult(output="ok")
    assert r.is_error is False


def test_tool_error_default_is_error():
    e = ToolError(output="bad")
    assert e.is_error is True


def test_tool_to_schema_uses_pydantic_json_schema():
    schema = _StubTool().to_schema()
    assert schema.name == "Stub"
    assert schema.description == "test stub"
    # JSON schema should describe the integer field
    assert "x" in schema.json_schema["properties"]
    assert schema.json_schema["properties"]["x"]["type"] == "integer"


def test_tool_default_is_not_read_only():
    assert _StubTool().is_read_only is False


def test_tool_context_starts_with_empty_read_files(tmp_path: Path):
    ctx = ToolContext(cwd=tmp_path)
    assert ctx.read_files == set()
    assert ctx.cwd == tmp_path


def test_tool_is_abstract():
    # Tool.call is abstract; cannot instantiate Tool directly.
    with pytest.raises(TypeError):
        Tool()  # type: ignore[abstract]


async def test_stub_tool_call_round_trip(tmp_path: Path):
    tool = _StubTool()
    args = _Args.model_validate({"x": 42})
    out = await tool.call(args, ToolContext(cwd=tmp_path))
    assert isinstance(out, ToolResult)
    assert out.output == "got 42"
