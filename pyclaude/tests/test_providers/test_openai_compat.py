"""OpenAICompatProvider unit tests.

Patches `openai.AsyncOpenAI.chat.completions.create` with a scripted async
iterator to simulate streaming.
"""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from pyclaude.providers.base import ProviderError
from pyclaude.providers.openai_compat import (
    OPENAI_COMPAT_PRESETS,
    OpenAICompatProvider,
    _to_openai_messages,
)
from pyclaude.types import ToolSchema, UnifiedMessage


class _AsyncIter:
    def __init__(self, items):
        self._items = items

    def __aiter__(self):
        return self._gen()

    async def _gen(self):
        for i in self._items:
            yield i


def _text_chunk(text: str):
    return SimpleNamespace(
        choices=[SimpleNamespace(delta=SimpleNamespace(content=text))],
        usage=None,
    )


def _usage_chunk(prompt=7, completion=3):
    return SimpleNamespace(
        choices=[],
        usage=SimpleNamespace(prompt_tokens=prompt, completion_tokens=completion),
    )


def _make_provider(events, vendor="deepseek") -> OpenAICompatProvider:
    p = OpenAICompatProvider(vendor=vendor, api_key="sk-fake")
    p._client = MagicMock()
    p._client.chat.completions.create = AsyncMock(return_value=_AsyncIter(events))
    return p


def test_init_rejects_unknown_vendor_without_base_url():
    with pytest.raises(ProviderError, match="Unknown vendor"):
        OpenAICompatProvider(vendor="not-real", api_key="sk-fake")


def test_init_requires_api_key_for_paid_vendors(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="API key not set"):
        OpenAICompatProvider(vendor="deepseek")


def test_ollama_does_not_require_api_key(monkeypatch):
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    # Should NOT raise
    p = OpenAICompatProvider(vendor="ollama")
    assert p.vendor == "ollama"


def test_presets_cover_expected_vendors():
    for v in ("openai", "deepseek", "qwen", "moonshot", "kimi", "glm", "yi", "ollama"):
        assert v in OPENAI_COMPAT_PRESETS
        assert OPENAI_COMPAT_PRESETS[v]["base_url"].startswith(("http://", "https://"))


async def test_stream_yields_text_and_usage():
    events = [
        _text_chunk("Hel"),
        _text_chunk("lo"),
        _text_chunk(" world"),
        _usage_chunk(prompt=12, completion=4),
    ]
    p = _make_provider(events)

    chunks = []
    async for c in p.stream(
        messages=[UnifiedMessage(role="user", content="hi")],
        model="deepseek-chat",
    ):
        chunks.append(c)

    text_chunks = [c for c in chunks if c.type == "text"]
    assert [c.text for c in text_chunks] == ["Hel", "lo", " world"]

    done = [c for c in chunks if c.type == "done"]
    assert len(done) == 1
    assert done[0].usage is not None
    assert done[0].usage.input_tokens == 12
    assert done[0].usage.output_tokens == 4


async def test_stream_skips_empty_deltas():
    events = [
        _text_chunk("ok"),
        # Empty delta (common in OpenAI streams — role-only first chunk)
        SimpleNamespace(
            choices=[SimpleNamespace(delta=SimpleNamespace(content=None))],
            usage=None,
        ),
    ]
    p = _make_provider(events)

    text = []
    async for c in p.stream(
        messages=[UnifiedMessage(role="user", content="hi")],
        model="deepseek-chat",
    ):
        if c.type == "text":
            text.append(c.text)
    assert text == ["ok"]


async def test_stream_tool_param_raises_in_phase1():
    p = OpenAICompatProvider(vendor="deepseek", api_key="sk-fake")
    with pytest.raises(NotImplementedError):
        async for _ in p.stream(
            messages=[UnifiedMessage(role="user", content="hi")],
            model="deepseek-chat",
            tools=[ToolSchema(name="Read", description="", json_schema={})],
        ):
            pass


async def test_stream_converts_sdk_exception_to_error_chunk():
    p = OpenAICompatProvider(vendor="deepseek", api_key="sk-fake")
    p._client = MagicMock()
    p._client.chat.completions.create = AsyncMock(side_effect=RuntimeError("kaboom"))

    chunks = []
    async for c in p.stream(
        messages=[UnifiedMessage(role="user", content="hi")],
        model="deepseek-chat",
    ):
        chunks.append(c)

    assert len(chunks) == 1
    assert chunks[0].type == "error"
    assert "kaboom" in (chunks[0].error or "")


def test_to_openai_messages_prepends_system():
    out = _to_openai_messages(
        [UnifiedMessage(role="user", content="hi")],
        system="you are helpful",
    )
    assert out[0] == {"role": "system", "content": "you are helpful"}
    assert out[1] == {"role": "user", "content": "hi"}


def test_to_openai_messages_passthrough_existing_system():
    out = _to_openai_messages(
        [
            UnifiedMessage(role="system", content="inner-system"),
            UnifiedMessage(role="user", content="hi"),
        ],
        system=None,
    )
    assert out == [
        {"role": "system", "content": "inner-system"},
        {"role": "user", "content": "hi"},
    ]


def test_to_openai_messages_rejects_tool_role():
    with pytest.raises(NotImplementedError):
        _to_openai_messages(
            [UnifiedMessage(role="tool", content="x", tool_call_id="t1")],
            system=None,
        )


def test_supports_tools_returns_true_by_default():
    p = OpenAICompatProvider(vendor="deepseek", api_key="sk-fake")
    assert p.supports_tools("deepseek-chat")
