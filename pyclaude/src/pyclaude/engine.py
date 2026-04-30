"""QueryEngine — the conversation loop.

When `EngineConfig.tools` is None (Phase 1 mode), `submit()` runs exactly one
provider turn: stream chunks out, append the assistant's text reply, return.

When tools are registered, `submit()` becomes an agent loop:

    user
    → assistant (text + tool_calls)
    → tool results appended as role="tool" messages
    → assistant (next turn)
    → ...
    → assistant emits no tool_calls → loop exits

The loop yields **every** chunk emitted by the provider across all inner
turns, plus a synthetic `tool_result` chunk after each tool runs (so the CLI
can render tool output inline). Token usage is accumulated across all inner
turns into `total_usage`.

`max_turns` caps runaway loops; if the model keeps requesting tools past the
cap, the engine yields an error chunk and stops without appending another
assistant message.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path

from pyclaude.providers.base import LLMProvider
from pyclaude.tools.base import ToolContext, ToolError, ToolOutcome
from pyclaude.tools.registry import ToolRegistry
from pyclaude.types import StreamChunk, TokenUsage, ToolCall, UnifiedMessage


@dataclass
class EngineConfig:
    provider: LLMProvider
    model: str
    system: str | None = None
    max_tokens: int = 4096
    temperature: float = 0.0
    #: Optional tool set. If None, the engine runs in Phase-1 text-only mode
    #: and never passes a `tools=` argument to the provider.
    tools: ToolRegistry | None = None
    #: Working directory threaded into every `ToolContext`.
    cwd: Path = field(default_factory=Path.cwd)
    #: Hard cap on the number of provider turns within a single `submit()`.
    #: Hit only when the model keeps requesting tools and never resolves.
    max_turns: int = 20


@dataclass
class QueryEngine:
    """Drives one conversation. Not thread-safe; use one per session."""

    config: EngineConfig
    messages: list[UnifiedMessage] = field(default_factory=list)
    total_usage: TokenUsage = field(default_factory=TokenUsage)
    # Files Read in this session. Threaded into ToolContext so Edit/Write can
    # enforce "Read first". Persists across submit() calls within a session.
    _read_files: set[Path] = field(default_factory=set, repr=False)

    async def submit(self, user_input: str) -> AsyncIterator[StreamChunk]:
        """Push a user message and stream the assistant's reply.

        Yields every `StreamChunk` from the provider. With tools registered,
        also yields a `tool_result` chunk after each tool execution and may
        loop through multiple provider turns before returning.
        """
        self.messages.append(UnifiedMessage(role="user", content=user_input))

        tool_schemas = self.config.tools.schemas() if self.config.tools else None

        for _turn in range(self.config.max_turns):
            text_parts: list[str] = []
            tool_calls: list[ToolCall] = []
            errored = False

            async for chunk in self.config.provider.stream(
                messages=self.messages,
                model=self.config.model,
                system=self.config.system,
                tools=tool_schemas,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
            ):
                if chunk.type == "text" and chunk.text is not None:
                    text_parts.append(chunk.text)
                elif chunk.type == "tool_call" and chunk.tool_call is not None:
                    tool_calls.append(chunk.tool_call)
                elif chunk.type == "error":
                    errored = True
                if chunk.usage is not None:
                    self.total_usage += chunk.usage
                yield chunk

            if errored:
                # Leave the user message in history but no assistant reply,
                # matching Phase-1 behavior so the caller can retry.
                return

            self.messages.append(
                UnifiedMessage(
                    role="assistant",
                    content="".join(text_parts) or None,
                    tool_calls=tool_calls,
                )
            )

            if not tool_calls:
                # Pure text reply — turn complete.
                return

            # Execute each tool call sequentially. Order matters: later tools
            # may depend on side effects from earlier ones in the same turn.
            for tc in tool_calls:
                outcome = await self._dispatch(tc)
                self.messages.append(
                    UnifiedMessage(
                        role="tool",
                        tool_call_id=tc.id,
                        content=outcome.output,
                    )
                )
                yield StreamChunk(
                    type="tool_result",
                    text=outcome.output,
                    tool_call=tc,
                    error=outcome.output if outcome.is_error else None,
                )

        # Fell off the loop — too many turns.
        yield StreamChunk(
            type="error",
            error=(
                f"Engine stopped after {self.config.max_turns} turns without "
                f"a final reply. The model kept requesting tools. Inspect the "
                f"transcript and either raise max_turns or refine the prompt."
            ),
        )

    async def _dispatch(self, tc: ToolCall) -> ToolOutcome:
        """Look up the tool, validate arguments, execute, and wrap exceptions."""
        registry = self.config.tools
        if registry is None:
            # Provider returned tool_calls despite us not advertising any.
            # Fail with a model-readable error rather than crashing.
            return ToolError(
                f"Tool '{tc.name}' was called but pyclaude has no tools "
                f"registered for this session.\n"
                f"Suggested next step: answer without tools, or report this "
                f"as a configuration bug."
            )

        tool = registry.get(tc.name)
        if tool is None:
            available = ", ".join(t.name for t in registry) or "(none)"
            return ToolError(
                f"Unknown tool '{tc.name}'.\n"
                f"Available tools: {available}.\n"
                f"Suggested next step: pick one of the available tools above, "
                f"or answer without tools if none fit."
            )

        try:
            args = tool.input_model.model_validate(tc.arguments)
        except Exception as e:  # noqa: BLE001 — pydantic ValidationError or anything else
            return ToolError(
                f"{tc.name} failed: invalid arguments.\n"
                f"Validation error: {e}\n"
                f"Expected schema: {tool.input_model.model_json_schema()}\n"
                f"Suggested next step: retry with arguments matching the schema above."
            )

        ctx = ToolContext(cwd=self.config.cwd, read_files=self._read_files)
        try:
            return await tool.call(args, ctx)
        except Exception as e:  # noqa: BLE001 — any tool bug surfaces here
            return ToolError(
                f"{tc.name} crashed unexpectedly: {type(e).__name__}: {e}\n"
                f"This is likely a bug in the tool itself, not invalid input.\n"
                f"Suggested next step: try a different approach, or report "
                f"the error if it blocks the task."
            )

    def clear(self) -> None:
        """Drop conversation history. Keeps `total_usage` for session stats."""
        self.messages.clear()
        self._read_files.clear()


__all__ = ["EngineConfig", "QueryEngine"]
