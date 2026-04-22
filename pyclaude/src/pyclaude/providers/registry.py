"""Provider resolution by model name.

Model names map to (provider_kind, model_id, vendor_hint) tuples. The
`resolve()` function returns a constructed `LLMProvider`.

Examples:
    resolve("claude-sonnet-4-6")      -> AnthropicProvider
    resolve("deepseek-chat")          -> OpenAICompatProvider(vendor="deepseek")
    resolve("qwen-plus")              -> OpenAICompatProvider(vendor="qwen")
    resolve("ollama:llama3.1")        -> OpenAICompatProvider(vendor="ollama"), model="llama3.1"
    resolve("gpt-4o-mini")            -> OpenAICompatProvider(vendor="openai")

You can override routing with an explicit `vendor=` argument when the model
name is ambiguous.
"""

from __future__ import annotations

from dataclasses import dataclass

from pyclaude.providers.anthropic_provider import AnthropicProvider
from pyclaude.providers.base import LLMProvider, ProviderError
from pyclaude.providers.openai_compat import OpenAICompatProvider


@dataclass
class ResolvedModel:
    """Result of resolving a user-supplied model string."""

    provider: LLMProvider
    #: Model id to send to the provider (may differ from user input, e.g. for
    #: `ollama:llama3.1` the user input contains the vendor prefix but the
    #: actual model id sent to Ollama is just `llama3.1`).
    model_id: str


# Prefix-based routing. Order matters for substring collisions, so we match
# the longest prefix first.
_OPENAI_COMPAT_PREFIXES: list[tuple[str, str]] = [
    ("deepseek", "deepseek"),
    ("qwen", "qwen"),
    ("moonshot", "moonshot"),
    ("kimi", "kimi"),
    ("glm", "glm"),
    ("yi-", "yi"),
    ("gpt-", "openai"),
    ("o1-", "openai"),
    ("o3-", "openai"),
    ("o4-", "openai"),
]


def resolve(
    model: str,
    vendor: str | None = None,
    api_key: str | None = None,
    base_url: str | None = None,
) -> ResolvedModel:
    """Construct the right provider for `model`.

    Args:
        model: Model identifier. May include a `vendor:` prefix (e.g.
            `ollama:llama3.1`) to force OpenAI-compat routing.
        vendor: Explicit vendor override. If given, bypasses prefix inference.
        api_key: Optional key override forwarded to the provider.
        base_url: Optional base URL override (required for custom vendors).
    """
    if not model:
        raise ProviderError("Model name is required.")

    # Explicit vendor:model syntax always wins.
    if ":" in model and vendor is None:
        prefix, rest = model.split(":", 1)
        if prefix in ("anthropic",):
            return ResolvedModel(
                provider=AnthropicProvider(api_key=api_key, base_url=base_url),
                model_id=rest,
            )
        # Otherwise assume it's an OpenAI-compat vendor prefix.
        return ResolvedModel(
            provider=OpenAICompatProvider(
                vendor=prefix, api_key=api_key, base_url=base_url
            ),
            model_id=rest,
        )

    if vendor:
        if vendor == "anthropic":
            return ResolvedModel(
                provider=AnthropicProvider(api_key=api_key, base_url=base_url),
                model_id=model,
            )
        return ResolvedModel(
            provider=OpenAICompatProvider(
                vendor=vendor, api_key=api_key, base_url=base_url
            ),
            model_id=model,
        )

    # Prefix-based inference.
    if model.startswith("claude-"):
        return ResolvedModel(
            provider=AnthropicProvider(api_key=api_key, base_url=base_url),
            model_id=model,
        )

    for prefix, inferred_vendor in _OPENAI_COMPAT_PREFIXES:
        if model.startswith(prefix):
            return ResolvedModel(
                provider=OpenAICompatProvider(
                    vendor=inferred_vendor, api_key=api_key, base_url=base_url
                ),
                model_id=model,
            )

    raise ProviderError(
        f"Cannot infer provider for model '{model}'. "
        f"Pass vendor=... or use 'vendor:model' syntax."
    )


def list_known_models() -> dict[str, list[str]]:
    """A non-exhaustive hint list of models we route correctly out of the box."""
    return {
        "anthropic": [
            "claude-opus-4-6",
            "claude-sonnet-4-6",
            "claude-haiku-4-5-20251001",
        ],
        "deepseek": ["deepseek-chat", "deepseek-reasoner"],
        "qwen": ["qwen-plus", "qwen-max", "qwen-turbo"],
        "moonshot": ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
        "glm": ["glm-4-plus", "glm-4-air"],
        "openai": ["gpt-4o", "gpt-4o-mini", "o1-mini"],
        "ollama": ["ollama:llama3.1", "ollama:qwen2.5"],
    }
