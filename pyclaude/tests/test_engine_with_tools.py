"""QueryEngine — agent loop with tools registered.

Covers the Phase 2 engine behavior. FakeProvider scripts both turns of a
read-tool-then-answer flow and the bad cases (unknown tool, invalid args,
crash, max_turns exceeded).
"""

from __future__ import annotations

from pathlib import Path

from pydantic import BaseModel

from pyclaude.engine import EngineConfig, QueryEngine
from pyclaude.tools.base import Tool, ToolResult
from pyclaude.tools.read import ReadTool
from pyclaude.tools.registry import ToolRegistry
from pyclaude.types import StreamChunk, ToolCall, UnifiedMessage

from .conftest import FakeProvider


async def collect(aiter):
    return [c async for c in aiter]


class _CrashArgs(BaseModel):
    pass


class _CrashTool(Tool):
    name = "Crash"
    description = "always crashes"
    input_model = _CrashArgs

    async def call(self, args, ctx):  # type: ignore[override]
        raise RuntimeError("kaboom")


class _CountArgs(BaseModel):
    n: int


class _CountTool(Tool):
    """Returns the same string every time. Used to drive infinite loops."""

    name = "Count"
    description = "test tool"
    input_model = _CountArgs

    async def call(self, args, ctx):  # type: ignore[override]
        return ToolResult(output=f"counted {args.n}")


async def test_no_tools_registered_keeps_phase1_behavior():
    """When tools=None the engine must not pass tools= and must not loop."""
    provider = FakeProvider(
        turns=[[StreamChunk(type="text", text="hi"), StreamChunk(type="done")]]
    )
    engine = QueryEngine(config=EngineConfig(provider=provider, model="m"))

    chunks = await collect(engine.submit("hello"))
    assert [c.type for c in chunks] == ["text", "done"]
    # Provider was called once with tools=None.
    assert provider.calls[0]["tools"] is None
    assert len(engine.messages) == 2  # user + assistant


async def test_tool_call_runs_tool_and_loops_to_final_answer(tmp_path: Path):
    target = tmp_path / "data.txt"
    target.write_text("alpha\nbeta\n")

    provider = FakeProvider(
        turns=[
            # Turn 1: assistant asks for Read
            [
                StreamChunk(type="text", text="reading the file"),
                StreamChunk(
                    type="tool_call",
                    tool_call=ToolCall(
                        id="call_1",
                        name="Read",
                        arguments={"file_path": str(target)},
                    ),
                ),
                StreamChunk(type="done"),
            ],
            # Turn 2: assistant answers based on the tool result
            [
                StreamChunk(type="text", text="The file has alpha and beta."),
                StreamChunk(type="done"),
            ],
        ]
    )
    registry = ToolRegistry([ReadTool()])
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider, model="m", tools=registry, cwd=tmp_path
        )
    )

    chunks = await collect(engine.submit("read it"))

    # Engine yielded provider chunks plus a tool_result between turns
    types = [c.type for c in chunks]
    assert "tool_call" in types
    assert "tool_result" in types

    # tool_result chunk carries both the call and the formatted output
    tr = next(c for c in chunks if c.type == "tool_result")
    assert tr.tool_call is not None and tr.tool_call.id == "call_1"
    assert "alpha" in (tr.text or "")
    assert tr.error is None  # success, not an error

    # Provider was called twice; second call sees the tool result in history
    assert len(provider.calls) == 2
    second_msgs = provider.calls[1]["messages"]
    assert any(m.role == "tool" and m.tool_call_id == "call_1" for m in second_msgs)

    # Final message history: user, assistant(call), tool, assistant(text)
    roles = [m.role for m in engine.messages]
    assert roles == ["user", "assistant", "tool", "assistant"]
    assistant_with_call = engine.messages[1]
    assert assistant_with_call.tool_calls and assistant_with_call.tool_calls[0].name == "Read"
    final_assistant = engine.messages[3]
    assert final_assistant.content == "The file has alpha and beta."


async def test_unknown_tool_returns_actionable_error(tmp_path: Path):
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(
                    type="tool_call",
                    tool_call=ToolCall(id="x", name="Bogus", arguments={}),
                ),
                StreamChunk(type="done"),
            ],
            [StreamChunk(type="text", text="ok"), StreamChunk(type="done")],
        ]
    )
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider,
            model="m",
            tools=ToolRegistry([ReadTool()]),
            cwd=tmp_path,
        )
    )
    chunks = await collect(engine.submit("go"))

    tr = next(c for c in chunks if c.type == "tool_result")
    assert tr.error is not None
    assert "Unknown tool 'Bogus'" in tr.error
    assert "Read" in tr.error  # available tools listed


async def test_invalid_arguments_return_actionable_error(tmp_path: Path):
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(
                    type="tool_call",
                    tool_call=ToolCall(
                        id="x",
                        name="Read",
                        arguments={"file_path": 123},  # wrong type
                    ),
                ),
                StreamChunk(type="done"),
            ],
            [StreamChunk(type="text", text="ok"), StreamChunk(type="done")],
        ]
    )
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider,
            model="m",
            tools=ToolRegistry([ReadTool()]),
            cwd=tmp_path,
        )
    )
    chunks = await collect(engine.submit("go"))

    tr = next(c for c in chunks if c.type == "tool_result")
    assert tr.error is not None
    assert "invalid arguments" in tr.error
    assert "Suggested next step" in tr.error


async def test_tool_crash_is_caught_and_reported(tmp_path: Path):
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(
                    type="tool_call",
                    tool_call=ToolCall(id="x", name="Crash", arguments={}),
                ),
                StreamChunk(type="done"),
            ],
            [StreamChunk(type="text", text="recovered"), StreamChunk(type="done")],
        ]
    )
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider,
            model="m",
            tools=ToolRegistry([_CrashTool()]),
            cwd=tmp_path,
        )
    )
    chunks = await collect(engine.submit("go"))

    tr = next(c for c in chunks if c.type == "tool_result")
    assert tr.error is not None
    assert "kaboom" in tr.error
    assert "RuntimeError" in tr.error
    # Engine kept running after the crash
    assert engine.messages[-1].content == "recovered"


async def test_max_turns_caps_runaway_loop(tmp_path: Path):
    # Every turn requests another Count tool — model never settles.
    runaway_turn = [
        StreamChunk(
            type="tool_call",
            tool_call=ToolCall(id="t", name="Count", arguments={"n": 1}),
        ),
        StreamChunk(type="done"),
    ]
    provider = FakeProvider(turns=[runaway_turn] * 10)

    engine = QueryEngine(
        config=EngineConfig(
            provider=provider,
            model="m",
            tools=ToolRegistry([_CountTool()]),
            cwd=tmp_path,
            max_turns=3,
        )
    )
    chunks = await collect(engine.submit("loop"))

    assert provider.calls and len(provider.calls) == 3
    # Final yielded chunk is an error explaining the cap
    err = next(c for c in chunks if c.type == "error")
    assert err.error is not None
    assert "3 turns" in err.error


async def test_provider_error_aborts_loop(tmp_path: Path):
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(type="text", text="partial"),
                StreamChunk(type="error", error="upstream 500"),
            ]
        ]
    )
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider,
            model="m",
            tools=ToolRegistry([ReadTool()]),
            cwd=tmp_path,
        )
    )
    chunks = await collect(engine.submit("hi"))

    assert any(c.type == "error" for c in chunks)
    # Backwards-compatible: assistant message NOT appended on error
    assert [m.role for m in engine.messages] == ["user"]


async def test_tools_schemas_are_passed_to_provider(tmp_path: Path):
    provider = FakeProvider(turns=[[StreamChunk(type="done")]])
    registry = ToolRegistry([ReadTool()])
    engine = QueryEngine(
        config=EngineConfig(provider=provider, model="m", tools=registry, cwd=tmp_path)
    )
    await collect(engine.submit("hi"))

    forwarded = provider.calls[0]["tools"]
    assert forwarded is not None
    assert [s.name for s in forwarded] == ["Read"]


async def test_clear_drops_read_files_too(tmp_path: Path):
    """clear() should reset the Read-then-Edit guardrail state."""
    target = tmp_path / "f.txt"
    target.write_text("x")
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(
                    type="tool_call",
                    tool_call=ToolCall(
                        id="r",
                        name="Read",
                        arguments={"file_path": str(target)},
                    ),
                ),
                StreamChunk(type="done"),
            ],
            [StreamChunk(type="text", text="done"), StreamChunk(type="done")],
        ]
    )
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider,
            model="m",
            tools=ToolRegistry([ReadTool()]),
            cwd=tmp_path,
        )
    )
    await collect(engine.submit("read it"))
    assert engine._read_files  # populated by ReadTool

    engine.clear()
    assert engine.messages == []
    assert engine._read_files == set()


async def test_assistant_message_records_tool_calls(tmp_path: Path):
    """Assistant turn that requested a tool must keep tool_calls in history."""
    target = tmp_path / "f.txt"
    target.write_text("hi")
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(type="text", text="let me check"),
                StreamChunk(
                    type="tool_call",
                    tool_call=ToolCall(
                        id="c1",
                        name="Read",
                        arguments={"file_path": str(target)},
                    ),
                ),
                StreamChunk(type="done"),
            ],
            [StreamChunk(type="text", text="ok"), StreamChunk(type="done")],
        ]
    )
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider,
            model="m",
            tools=ToolRegistry([ReadTool()]),
            cwd=tmp_path,
        )
    )
    await collect(engine.submit("go"))

    asst = engine.messages[1]
    assert isinstance(asst, UnifiedMessage)
    assert asst.role == "assistant"
    assert asst.content == "let me check"
    assert len(asst.tool_calls) == 1
    assert asst.tool_calls[0].id == "c1"
