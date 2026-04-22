"""QueryEngine tests using FakeProvider (no real SDK calls)."""

from __future__ import annotations

from pyclaude.engine import EngineConfig, QueryEngine
from pyclaude.types import StreamChunk, TokenUsage, UnifiedMessage

from .conftest import FakeProvider


async def collect(aiter):
    return [c async for c in aiter]


async def test_single_turn_appends_assistant_message():
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(type="text", text="hel"),
                StreamChunk(type="text", text="lo"),
                StreamChunk(type="done", usage=TokenUsage(input_tokens=5, output_tokens=2)),
            ]
        ]
    )
    engine = QueryEngine(config=EngineConfig(provider=provider, model="fake-1"))
    chunks = await collect(engine.submit("hi"))

    # 3 chunks yielded (2 text + 1 done)
    assert len(chunks) == 3
    # User + assistant appended
    assert len(engine.messages) == 2
    assert engine.messages[0] == UnifiedMessage(role="user", content="hi")
    assert engine.messages[1].role == "assistant"
    assert engine.messages[1].content == "hello"
    # Usage accumulated
    assert engine.total_usage.input_tokens == 5
    assert engine.total_usage.output_tokens == 2


async def test_multiple_turns_preserve_history():
    provider = FakeProvider(
        turns=[
            [StreamChunk(type="text", text="A"), StreamChunk(type="done")],
            [StreamChunk(type="text", text="B"), StreamChunk(type="done")],
        ]
    )
    engine = QueryEngine(config=EngineConfig(provider=provider, model="fake-1"))
    await collect(engine.submit("first"))
    await collect(engine.submit("second"))

    # user, assistant, user, assistant
    assert [m.role for m in engine.messages] == ["user", "assistant", "user", "assistant"]
    assert engine.messages[1].content == "A"
    assert engine.messages[3].content == "B"

    # Second provider call should see the full history
    second_call = provider.calls[1]
    assert len(second_call["messages"]) == 3  # user, assistant, user(just appended)


async def test_error_chunk_does_not_append_assistant():
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(type="text", text="partial"),
                StreamChunk(type="error", error="network blew up"),
            ]
        ]
    )
    engine = QueryEngine(config=EngineConfig(provider=provider, model="fake-1"))
    chunks = await collect(engine.submit("hi"))

    assert any(c.type == "error" for c in chunks)
    # User message is preserved; assistant message is NOT (so caller can retry)
    assert [m.role for m in engine.messages] == ["user"]


async def test_clear_resets_messages_but_keeps_usage():
    provider = FakeProvider(
        turns=[
            [
                StreamChunk(type="text", text="x"),
                StreamChunk(type="done", usage=TokenUsage(input_tokens=3)),
            ]
        ]
    )
    engine = QueryEngine(config=EngineConfig(provider=provider, model="fake-1"))
    await collect(engine.submit("hi"))
    assert engine.total_usage.input_tokens == 3
    assert len(engine.messages) == 2

    engine.clear()
    assert engine.messages == []
    assert engine.total_usage.input_tokens == 3  # usage preserved


async def test_system_prompt_is_forwarded():
    provider = FakeProvider(
        turns=[[StreamChunk(type="done")]]
    )
    engine = QueryEngine(
        config=EngineConfig(
            provider=provider, model="fake-1", system="you are a test bot"
        )
    )
    await collect(engine.submit("hi"))
    assert provider.calls[0]["system"] == "you are a test bot"
    assert provider.calls[0]["model"] == "fake-1"


async def test_empty_text_becomes_none_content():
    provider = FakeProvider(turns=[[StreamChunk(type="done")]])
    engine = QueryEngine(config=EngineConfig(provider=provider, model="fake-1"))
    await collect(engine.submit("hi"))
    # No text chunks → assistant.content is None (not empty string)
    assert engine.messages[1].content is None
