"""Tool framework for pyclaude.

A `Tool` is something the model can call. Every tool defines:
- a JSON schema for its input (via a pydantic model),
- an async `call()` returning either `ToolResult` (success) or `ToolError`
  (failure formatted for the model — see ADR 0002).

The engine collects tools in a `ToolRegistry`, exposes their schemas to the
provider, and dispatches incoming `ToolCall`s to the matching tool.
"""

from __future__ import annotations

from pyclaude.tools.base import (
    Tool,
    ToolContext,
    ToolError,
    ToolOutcome,
    ToolResult,
)
from pyclaude.tools.read import ReadTool
from pyclaude.tools.registry import ToolRegistry

__all__ = [
    "ReadTool",
    "Tool",
    "ToolContext",
    "ToolError",
    "ToolOutcome",
    "ToolRegistry",
    "ToolResult",
]
