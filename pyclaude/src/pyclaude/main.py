"""Click entry point."""

from __future__ import annotations

import asyncio

import click

from pyclaude.cli.repl import run_repl
from pyclaude.config import DEFAULT_MODEL


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option("-m", "--model", default=DEFAULT_MODEL, show_default=True, help="Model id.")
@click.option(
    "--vendor",
    default=None,
    help="Force vendor routing (anthropic, deepseek, qwen, moonshot, glm, yi, openai, ollama).",
)
@click.option("--api-key", default=None, help="Override API key.")
@click.option("--base-url", default=None, help="Override base URL for OpenAI-compat vendors.")
@click.option(
    "--system",
    default=None,
    help="System prompt. If omitted, the provider's default behaviour is used.",
)
def cli(
    model: str,
    vendor: str | None,
    api_key: str | None,
    base_url: str | None,
    system: str | None,
) -> None:
    """pyclaude — a Python rewrite of Claude Code with multi-LLM support."""
    asyncio.run(
        run_repl(
            model=model,
            vendor=vendor,
            api_key=api_key,
            base_url=base_url,
            system=system,
        )
    )


if __name__ == "__main__":  # pragma: no cover
    cli()
