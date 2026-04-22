"""QueryEngine — the conversation loop.

Phase 1 scope: text-only. Each `submit()` pushes one user turn, streams the
model's reply, and appends the assistant message to history. Tool calls and
permission checks land in Phase 2.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from pyclaude.providers.base import LLMProvider
from pyclaude.types import StreamChunk, TokenUsage, UnifiedMessage


@dataclass
class EngineConfig:
    provider: LLMProvider
    model: str
    system: str | None = None
    max_tokens: int = 4096
    temperature: float = 0.0


@dataclass
class QueryEngine:
    """Drives one conversation. Not thread-safe; use one per session."""

    config: EngineConfig
    messages: list[UnifiedMessage] = field(default_factory=list)
    total_usage: TokenUsage = field(default_factory=TokenUsage)

    async def submit(self, user_input: str) -> AsyncIterator[StreamChunk]:
        """Push a user message and stream the assistant's reply.

        Yields every `StreamChunk` from the provider. When the stream ends,
        the assistant's accumulated text is appended to `self.messages`.
        """
        self.messages.append(UnifiedMessage(role="user", content=user_input))

        text_parts: list[str] = []
        errored = False

        async for chunk in self.config.provider.stream(
            messages=self.messages,
            model=self.config.model,
            system=self.config.system,
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
        ):
            if chunk.type == "text" and chunk.text is not None:
                text_parts.append(chunk.text)
            elif chunk.type == "error":
                errored = True
            if chunk.usage is not None:
                self.total_usage += chunk.usage
            yield chunk

        # Only record a successful reply. A failed turn leaves the user message
        # in history but no assistant response — the caller can retry.
        if not errored:
            self.messages.append(
                UnifiedMessage(role="assistant", content="".join(text_parts) or None)
            )

    def clear(self) -> None:
        """Drop conversation history. Keeps `total_usage` for session stats."""
        self.messages.clear()
