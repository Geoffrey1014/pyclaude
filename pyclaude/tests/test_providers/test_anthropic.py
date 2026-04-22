"""AnthropicProvider unit tests.

We patch the underlying `anthropic.AsyncAnthropic.messages.stream` to return
a scripted sequence of events — no network, no real SDK HTTP.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from pyclaude.providers.anthropic_provider import (
    AnthropicProvider,
    _to_anthropic_messages,
)
from pyclaude.providers.base import ProviderError
from pyclaude.types import ToolSchema, UnifiedMessage


class _FakeStream:
    """Mimics `anthropic.AsyncMessageStream` as an async context manager + iterator."""

    def __init__(self, events):
        self._events = events

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return None

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for e in self._events:
            yield e


def _make_provider_with_events(events) -> AnthropicProvider:
    p = AnthropicProvider(api_key="sk-fake")
    # Replace the SDK call with a synchronous function returning our fake stream.
    p._client = MagicMock()
    p._client.messages.stream = lambda **kwargs: _FakeStream(events)
    return p


def _text_delta(text: str):
    return SimpleNamespace(
        type="content_block_delta",
        delta=SimpleNamespace(type="text_delta", text=text),
    )


def _message_start(input_tokens=10):
    return SimpleNamespace(
        type="message_start",
        message=SimpleNamespace(
            usage=SimpleNamespace(
                input_tokens=input_tokens,
                cache_read_input_tokens=0,
                cache_creation_input_tokens=0,
            )
        ),
    )


def _message_delta(output_tokens=5):
    return SimpleNamespace(
        type="message_delta",
        usage=SimpleNamespace(output_tokens=output_tokens),
    )


def test_init_without_api_key_raises(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="ANTHROPIC_API_KEY"):
        AnthropicProvider()


def test_supports_tools_for_claude_models():
    p = AnthropicProvider(api_key="sk-fake")
    assert p.supports_tools("claude-sonnet-4-6")
    assert not p.supports_tools("gpt-4o")


async def test_stream_yields_text_then_done_with_usage():
    events = [
        _message_start(input_tokens=42),
        _text_delta("hel"),
        _text_delta("lo"),
        _message_delta(output_tokens=11),
    ]
    p = _make_provider_with_events(events)

    chunks = []
    async for c in p.stream(
        messages=[UnifiedMessage(role="user", content="hi")],
        model="claude-sonnet-4-6",
    ):
        chunks.append(c)

    types_seen = [c.type for c in chunks]
    assert types_seen == ["text", "text", "done"]
    assert chunks[0].text == "hel"
    assert chunks[1].text == "lo"
    assert chunks[2].usage is not None
    assert chunks[2].usage.input_tokens == 42
    assert chunks[2].usage.output_tokens == 11


async def test_stream_tool_param_raises_in_phase1():
    p = AnthropicProvider(api_key="sk-fake")
    tools = [ToolSchema(name="Read", description="", json_schema={})]
    with pytest.raises(NotImplementedError):
        async for _ in p.stream(
            messages=[UnifiedMessage(role="user", content="hi")],
            model="claude-sonnet-4-6",
            tools=tools,
        ):
            pass


async def test_stream_converts_sdk_exception_to_error_chunk():
    def _boom(**_):
        raise RuntimeError("kaboom")

    p = AnthropicProvider(api_key="sk-fake")
    p._client = MagicMock()
    p._client.messages.stream = _boom

    chunks = []
    async for c in p.stream(
        messages=[UnifiedMessage(role="user", content="hi")],
        model="claude-sonnet-4-6",
    ):
        chunks.append(c)

    assert len(chunks) == 1
    assert chunks[0].type == "error"
    assert "kaboom" in (chunks[0].error or "")


def test_to_anthropic_messages_strips_system_role():
    msgs = [
        UnifiedMessage(role="system", content="ignored"),
        UnifiedMessage(role="user", content="hi"),
        UnifiedMessage(role="assistant", content="ok"),
    ]
    out = _to_anthropic_messages(msgs)
    assert [m["role"] for m in out] == ["user", "assistant"]
    assert out[0]["content"] == "hi"


def test_to_anthropic_messages_rejects_tool_role():
    with pytest.raises(NotImplementedError):
        _to_anthropic_messages(
            [UnifiedMessage(role="tool", content="x", tool_call_id="t1")]
        )
