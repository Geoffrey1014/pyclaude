"""Shared fixtures.

FakeProvider is the main tool here — it lets us exercise QueryEngine without
hitting any real SDK.
"""

from __future__ import annotations

from collections.abc import AsyncIterator

from pyclaude.providers.base import LLMProvider
from pyclaude.types import StreamChunk, ToolSchema, UnifiedMessage


class FakeProvider(LLMProvider):
    """Replay pre-scripted chunk sequences.

    Each call to `stream()` consumes the next item from `turns`. A turn is
    a list of chunks to emit sequentially. Useful for testing engine behavior
    across multiple back-and-forth turns.
    """

    name = "fake"

    def __init__(self, turns: list[list[StreamChunk]]) -> None:
        self.turns = turns
        self._turn_idx = 0
        self.calls: list[dict] = []  # records each stream() invocation

    def supports_tools(self, model: str) -> bool:
        return True

    async def stream(
        self,
        messages: list[UnifiedMessage],
        model: str,
        system: str | None = None,
        tools: list[ToolSchema] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> AsyncIterator[StreamChunk]:
        self.calls.append(
            {
                "messages": list(messages),
                "model": model,
                "system": system,
                "tools": tools,
                "max_tokens": max_tokens,
                "temperature": temperature,
            }
        )
        if self._turn_idx >= len(self.turns):
            raise AssertionError(
                f"FakeProvider asked for turn {self._turn_idx} "
                f"but only {len(self.turns)} scripted."
            )
        chunks = self.turns[self._turn_idx]
        self._turn_idx += 1
        for c in chunks:
            yield c
