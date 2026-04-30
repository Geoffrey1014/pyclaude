"""Tool abstraction.

Design notes:
- `ToolError` is a return value, not a raised exception. Per ADR 0002, error
  messages are read by the model on the next turn — they are prompts. Every
  `ToolError.output` should say what failed, why it likely failed, and what
  the model should do next.
- `ToolContext` is per-call state threaded through by the engine. The
  `read_files` set lets Edit/Write enforce "you must Read first" without
  any tool reaching back into the engine.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import BaseModel

from pyclaude.types import ToolSchema


@dataclass
class ToolContext:
    """Per-call state the engine threads through every tool invocation.

    `read_files` accumulates absolute, resolved paths that have been Read
    in this session — Edit/Write check membership before allowing a write.
    """

    cwd: Path
    read_files: set[Path] = field(default_factory=set)


@dataclass
class ToolResult:
    """A successful tool invocation. `output` is the string returned to the model."""

    output: str
    is_error: bool = False


@dataclass
class ToolError:
    """A failed tool invocation, formatted for the model.

    The model will see `output` as the body of the next `tool` message. Treat
    it as prompt text: state the failure, the likely cause, and the suggested
    next step. See ADR 0002 for the rationale.
    """

    output: str
    is_error: bool = True


ToolOutcome = ToolResult | ToolError


class Tool(ABC):
    """Abstract base for all tools.

    Subclasses set `name`, `description`, and `input_model` (a pydantic
    BaseModel describing arguments), and implement `call()`.
    """

    #: Tool name as exposed to the model. Should be a stable identifier.
    name: str = ""

    #: Human-readable description shown to the model. This is part of the
    #: prompt — it should describe what the tool does, when to use it, and
    #: any CRITICAL constraints (per ADR 0002).
    description: str = ""

    #: Pydantic model describing the tool's input. The JSON Schema generated
    #: from this is what the provider sends to the model.
    input_model: type[BaseModel]

    @property
    def is_read_only(self) -> bool:
        """Whether the tool only observes state (used by the permission layer).

        Read-only tools bypass user prompting in `normal` mode. Defaults to
        False — only override on tools that genuinely never mutate anything.
        """
        return False

    @abstractmethod
    async def call(self, args: BaseModel, ctx: ToolContext) -> ToolOutcome:
        """Execute the tool. Return ToolResult on success, ToolError on failure."""
        raise NotImplementedError

    def to_schema(self) -> ToolSchema:
        return ToolSchema(
            name=self.name,
            description=self.description,
            json_schema=self.input_model.model_json_schema(),
        )
