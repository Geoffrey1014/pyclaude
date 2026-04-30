"""Tool registry — name-keyed collection of available tools.

The engine holds one `ToolRegistry` per session. Insertion order is preserved
so the model sees tools in the order they were registered (which matters for
prompt readability).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator

from pyclaude.tools.base import Tool
from pyclaude.types import ToolSchema


class ToolRegistry:
    """Insertion-ordered, name-keyed collection of tools."""

    def __init__(self, tools: Iterable[Tool] = ()) -> None:
        self._tools: dict[str, Tool] = {}
        for t in tools:
            self.register(t)

    def register(self, tool: Tool) -> None:
        if not tool.name:
            raise ValueError(
                f"{type(tool).__name__}.name is empty. Every tool must declare a name."
            )
        if tool.name in self._tools:
            raise ValueError(
                f"Tool '{tool.name}' is already registered. "
                f"Names must be unique within a registry."
            )
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def schemas(self) -> list[ToolSchema]:
        return [t.to_schema() for t in self._tools.values()]

    def __contains__(self, name: object) -> bool:
        return isinstance(name, str) and name in self._tools

    def __iter__(self) -> Iterator[Tool]:
        return iter(self._tools.values())

    def __len__(self) -> int:
        return len(self._tools)
