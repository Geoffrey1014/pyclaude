"""Provider abstract base class.

A provider wraps a vendor SDK (anthropic, openai, ...) and translates
between the vendor's wire format and the unified types in `pyclaude.types`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator

from pyclaude.types import StreamChunk, ToolSchema, UnifiedMessage


class ProviderError(Exception):
    """Raised when a provider encounters an unrecoverable error.

    For transient / stream-level errors, providers should emit
    `StreamChunk(type="error", error=...)` instead so the caller can decide
    what to do.
    """


class LLMProvider(ABC):
    """Abstract base class for LLM providers.

    Implementations must be safe to share across concurrent `stream()`
    invocations (i.e. no mutable per-call state on the instance).
    """

    #: Short identifier, e.g. "anthropic" or "openai_compat".
    name: str = "base"

    @abstractmethod
    def stream(
        self,
        messages: list[UnifiedMessage],
        model: str,
        system: str | None = None,
        tools: list[ToolSchema] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> AsyncIterator[StreamChunk]:
        """Stream a response from the model.

        Must yield at least one chunk. The terminal chunk should be either
        `type="done"` (with `usage` populated if the API reports it) or
        `type="error"`.
        """
        raise NotImplementedError

    @abstractmethod
    def supports_tools(self, model: str) -> bool:
        """Whether the given model supports tool/function calling."""
        raise NotImplementedError
