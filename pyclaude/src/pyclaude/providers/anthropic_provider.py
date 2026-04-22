"""Anthropic (Claude) provider.

Phase 1 scope: text streaming only. Tool-use handling is deferred to Phase 2.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING

from pyclaude.providers.base import LLMProvider, ProviderError
from pyclaude.types import StreamChunk, TokenUsage, ToolSchema, UnifiedMessage

if TYPE_CHECKING:
    import anthropic


class AnthropicProvider(LLMProvider):
    """Wraps `anthropic.AsyncAnthropic`.

    Model ids: `claude-opus-4-6`, `claude-sonnet-4-6`, `claude-haiku-4-5-20251001`.
    """

    name = "anthropic"

    # Models known to support tool use. In Phase 1 we don't exercise this,
    # but keeping the list here means Phase 2 just needs to flip a flag.
    _TOOL_CAPABLE_PREFIXES = ("claude-",)

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        # Imported lazily so tests that don't use this provider don't need the SDK.
        import anthropic

        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ProviderError(
                "ANTHROPIC_API_KEY not set. Export it or pass api_key=..."
            )
        self._client: anthropic.AsyncAnthropic = anthropic.AsyncAnthropic(
            api_key=key,
            base_url=base_url,
        )

    def supports_tools(self, model: str) -> bool:
        return model.startswith(self._TOOL_CAPABLE_PREFIXES)

    async def stream(
        self,
        messages: list[UnifiedMessage],
        model: str,
        system: str | None = None,
        tools: list[ToolSchema] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> AsyncIterator[StreamChunk]:
        if tools:
            # Phase 2 will handle tool schemas; fail loudly so we notice.
            raise NotImplementedError(
                "AnthropicProvider: tool use is not implemented in Phase 1."
            )

        anth_messages = _to_anthropic_messages(messages)

        kwargs: dict = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": anth_messages,
        }
        if system:
            kwargs["system"] = system

        usage = TokenUsage()

        try:
            async with self._client.messages.stream(**kwargs) as stream:
                async for event in stream:
                    # SDK surfaces text deltas as string events via text_stream,
                    # but the raw event stream is easier to reason about for
                    # future tool-use support. For Phase 1 we only care about
                    # text content_block_delta events.
                    if event.type == "content_block_delta":
                        delta = getattr(event, "delta", None)
                        if delta is not None and getattr(delta, "type", None) == "text_delta":
                            yield StreamChunk(type="text", text=delta.text)
                    elif event.type == "message_delta":
                        # Incremental usage (output tokens accumulate here).
                        u = getattr(event, "usage", None)
                        if u is not None:
                            usage.output_tokens = getattr(u, "output_tokens", usage.output_tokens)
                    elif event.type == "message_start":
                        u = getattr(event.message, "usage", None)
                        if u is not None:
                            usage.input_tokens = getattr(u, "input_tokens", 0)
                            usage.cache_read_tokens = getattr(
                                u, "cache_read_input_tokens", 0
                            ) or 0
                            usage.cache_creation_tokens = getattr(
                                u, "cache_creation_input_tokens", 0
                            ) or 0
        except Exception as e:  # noqa: BLE001 — surface any SDK-level failure as a stream error
            yield StreamChunk(type="error", error=f"{type(e).__name__}: {e}")
            return

        yield StreamChunk(type="done", usage=usage)


def _to_anthropic_messages(messages: list[UnifiedMessage]) -> list[dict]:
    """Convert unified messages to Anthropic's wire format.

    Anthropic requires strictly alternating user/assistant roles and does not
    accept `system` entries inside `messages` (system is a top-level param).
    Tool messages are deferred to Phase 2.
    """
    out: list[dict] = []
    for m in messages:
        if m.role == "system":
            # System prompts are passed via the top-level `system` kwarg,
            # so they must be filtered out here.
            continue
        if m.role == "tool":
            raise NotImplementedError("Tool role messages are handled in Phase 2.")
        if m.role not in ("user", "assistant"):
            raise ProviderError(f"Unsupported role for Anthropic: {m.role}")
        out.append({"role": m.role, "content": m.content or ""})
    return out
