"""Unified message & streaming types shared across providers.

All LLM providers (Anthropic, OpenAI-compatible, future ones) normalize their
wire formats into these dataclasses so the engine and tools can stay
provider-agnostic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["user", "assistant", "system", "tool"]
ChunkType = Literal["text", "tool_call", "tool_result", "done", "error"]


@dataclass
class ToolCall:
    """A single tool invocation requested by the model.

    `arguments` is the parsed object — providers are responsible for
    accumulating partial JSON deltas (OpenAI streams tool args as fragments)
    before emitting the `ToolCall`.
    """

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass
class UnifiedMessage:
    """A single message in a conversation.

    - role="user" / "assistant" / "system": `content` holds text.
    - role="assistant" with tool calls: `content` may be None, `tool_calls` populated.
    - role="tool": response to a tool call; `tool_call_id` links to the request.
    """

    role: Role
    content: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    tool_call_id: str | None = None


@dataclass
class ToolSchema:
    """Tool definition in a provider-agnostic shape.

    `json_schema` is a JSON Schema object describing the tool's input.
    """

    name: str
    description: str
    json_schema: dict[str, Any]


@dataclass
class TokenUsage:
    """Token usage accounting. All fields are additive."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0

    def __add__(self, other: TokenUsage) -> TokenUsage:
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_creation_tokens=self.cache_creation_tokens + other.cache_creation_tokens,
        )

    def __iadd__(self, other: TokenUsage) -> TokenUsage:
        self.input_tokens += other.input_tokens
        self.output_tokens += other.output_tokens
        self.cache_read_tokens += other.cache_read_tokens
        self.cache_creation_tokens += other.cache_creation_tokens
        return self


@dataclass
class StreamChunk:
    """One unit emitted from `LLMProvider.stream()`.

    - "text": `text` populated.
    - "tool_call": `tool_call` populated (full call — providers buffer internally).
    - "tool_result": engine-emitted after a tool runs. `text` holds the result
      string; `tool_call` references the originating call; `error` is set
      iff the tool returned a `ToolError`.
    - "done": final chunk, `usage` should be populated here.
    - "error": `error` describes what went wrong; stream will end after this.
    """

    type: ChunkType
    text: str | None = None
    tool_call: ToolCall | None = None
    usage: TokenUsage | None = None
    error: str | None = None
