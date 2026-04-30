"""ReadTool — happy path + every error mode in tools/read.py."""

from __future__ import annotations

from pathlib import Path

from pyclaude.tools.base import ToolContext, ToolError, ToolResult
from pyclaude.tools.read import ReadInput, ReadTool


async def _run(tool: ReadTool, args: dict, cwd: Path, read_files: set | None = None):
    ctx = ToolContext(cwd=cwd, read_files=read_files if read_files is not None else set())
    return await tool.call(ReadInput.model_validate(args), ctx), ctx


async def test_reads_small_file_with_line_numbers(tmp_path: Path):
    p = tmp_path / "hello.txt"
    p.write_text("first\nsecond\nthird\n")

    out, _ = await _run(ReadTool(), {"file_path": str(p)}, cwd=tmp_path)

    assert isinstance(out, ToolResult)
    assert out.output == "1\tfirst\n2\tsecond\n3\tthird"


async def test_marks_file_as_read(tmp_path: Path):
    p = tmp_path / "f.txt"
    p.write_text("x")

    _, ctx = await _run(ReadTool(), {"file_path": str(p)}, cwd=tmp_path)
    assert p.resolve() in ctx.read_files


async def test_relative_path_returns_actionable_error(tmp_path: Path):
    out, _ = await _run(ReadTool(), {"file_path": "relative.txt"}, cwd=tmp_path)
    assert isinstance(out, ToolError)
    assert "not absolute" in out.output
    assert str(tmp_path) in out.output  # error mentions cwd as remediation
    assert "Suggested next step" in out.output


async def test_missing_file_returns_actionable_error(tmp_path: Path):
    p = tmp_path / "ghost.txt"
    out, _ = await _run(ReadTool(), {"file_path": str(p)}, cwd=tmp_path)
    assert isinstance(out, ToolError)
    assert "no file at" in out.output
    assert "Glob" in out.output  # error suggests using Glob


async def test_directory_returns_actionable_error(tmp_path: Path):
    out, _ = await _run(ReadTool(), {"file_path": str(tmp_path)}, cwd=tmp_path)
    assert isinstance(out, ToolError)
    assert "directory" in out.output


async def test_binary_file_returns_actionable_error(tmp_path: Path):
    p = tmp_path / "bin.dat"
    p.write_bytes(b"\xff\xfe\x00\x01\x02")
    out, _ = await _run(ReadTool(), {"file_path": str(p)}, cwd=tmp_path)
    assert isinstance(out, ToolError)
    assert "UTF-8" in out.output
    assert "binary" in out.output.lower()


async def test_offset_and_limit(tmp_path: Path):
    p = tmp_path / "big.txt"
    p.write_text("\n".join(f"line{i}" for i in range(1, 11)))

    out, _ = await _run(
        ReadTool(), {"file_path": str(p), "offset": 3, "limit": 2}, cwd=tmp_path
    )
    assert isinstance(out, ToolResult)
    # Lines 4 and 5 (1-indexed display)
    assert out.output.startswith("4\tline4\n5\tline5")
    # Continuation hint for the remaining lines
    assert "use offset=5 to continue" in out.output.lower()


async def test_offset_past_end_returns_actionable_error(tmp_path: Path):
    p = tmp_path / "small.txt"
    p.write_text("only one line")
    out, _ = await _run(
        ReadTool(), {"file_path": str(p), "offset": 100}, cwd=tmp_path
    )
    assert isinstance(out, ToolError)
    assert "past end of file" in out.output


async def test_empty_file_returns_explicit_message(tmp_path: Path):
    p = tmp_path / "empty.txt"
    p.write_text("")
    out, _ = await _run(ReadTool(), {"file_path": str(p)}, cwd=tmp_path)
    assert isinstance(out, ToolResult)
    assert "empty" in out.output.lower()


async def test_is_read_only():
    assert ReadTool().is_read_only is True


async def test_schema_is_well_formed():
    schema = ReadTool().to_schema()
    assert schema.name == "Read"
    props = schema.json_schema["properties"]
    assert "file_path" in props
    assert "offset" in props
    assert "limit" in props
    # CRITICAL guidance must reach the model via the description
    assert "absolute" in schema.description.lower()
    assert "CRITICAL" in schema.description
