"""Interactive REPL.

Uses `prompt_toolkit` for input so streaming output and Ctrl+C interruption
work well together. Streamed text is rendered via `rich.Console`.
"""

from __future__ import annotations

import asyncio

from prompt_toolkit import PromptSession
from prompt_toolkit.patch_stdout import patch_stdout

from pyclaude.cli import display
from pyclaude.engine import EngineConfig, QueryEngine
from pyclaude.providers.registry import resolve


async def run_repl(
    model: str,
    vendor: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
    system: str | None = None,
) -> None:
    resolved = resolve(model=model, vendor=vendor, api_key=api_key, base_url=base_url)
    engine = QueryEngine(
        config=EngineConfig(
            provider=resolved.provider,
            model=resolved.model_id,
            system=system,
        )
    )

    display.banner(model=resolved.model_id, vendor=resolved.provider.name)

    session: PromptSession = PromptSession()

    while True:
        try:
            with patch_stdout():
                user_input = await session.prompt_async("> ")
        except (EOFError, KeyboardInterrupt):
            display.info("bye.")
            return

        user_input = user_input.strip()
        if not user_input:
            continue
        if user_input in ("/exit", "/quit"):
            display.info("bye.")
            return
        if user_input == "/clear":
            engine.clear()
            display.info("history cleared.")
            continue

        try:
            await _run_one_turn(engine, user_input)
        except asyncio.CancelledError:
            display.finish_stream()
            display.info("(interrupted)")


async def _run_one_turn(engine: QueryEngine, user_input: str) -> None:
    """Stream one assistant reply. Caller handles CancelledError."""
    async for chunk in engine.submit(user_input):
        if chunk.type == "text" and chunk.text:
            display.stream_text(chunk.text)
        elif chunk.type == "error":
            display.finish_stream()
            display.error(chunk.error or "unknown error")
            return
        elif chunk.type == "done":
            display.finish_stream()
            if chunk.usage is not None:
                display.usage_line(chunk.usage)
            return
