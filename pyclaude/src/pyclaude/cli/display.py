"""Thin wrapper around `rich.Console` for consistent styling."""

from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from pyclaude.types import TokenUsage

_console = Console()


def console() -> Console:
    return _console


def banner(model: str, vendor: str) -> None:
    _console.print(
        Panel.fit(
            Text.assemble(
                ("pyclaude", "bold cyan"),
                ("  ", ""),
                (f"model={model}", "dim"),
                ("  ", ""),
                (f"vendor={vendor}", "dim"),
                ("\n", ""),
                ("Type your message. ", "dim"),
                ("Ctrl+C", "bold yellow"),
                (" to interrupt, ", "dim"),
                ("Ctrl+D", "bold yellow"),
                (" to exit.", "dim"),
            ),
            border_style="cyan",
        )
    )


def stream_text(text: str) -> None:
    """Append streamed text to the current line without a trailing newline."""
    _console.print(text, end="", highlight=False, soft_wrap=True)


def finish_stream() -> None:
    """Close out a streamed assistant reply with a newline."""
    _console.print()


def error(msg: str) -> None:
    _console.print(f"[red]error:[/red] {msg}")


def info(msg: str) -> None:
    _console.print(f"[dim]{msg}[/dim]")


def user_prompt_marker() -> None:
    _console.print("[bold green]>[/bold green] ", end="")


def usage_line(usage: TokenUsage) -> None:
    _console.print(
        f"[dim]tokens: in={usage.input_tokens} out={usage.output_tokens}"
        f" (cache_read={usage.cache_read_tokens}, cache_write={usage.cache_creation_tokens})[/dim]"
    )
