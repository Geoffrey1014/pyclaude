"""OpenAI-compatible provider.

Covers OpenAI and any vendor that speaks the Chat Completions API:
DeepSeek, Qwen/DashScope, Moonshot/Kimi, Zhipu GLM, 01.AI Yi, local Ollama.

Phase 1 scope: text streaming only. Tool-use parsing is deferred to Phase 2.
"""

from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, Any, cast

from pyclaude.providers.base import LLMProvider, ProviderError
from pyclaude.types import StreamChunk, TokenUsage, ToolSchema, UnifiedMessage

if TYPE_CHECKING:
    import openai


# Known OpenAI-compatible endpoints. Picked to match the MVP plan.
OPENAI_COMPAT_PRESETS: dict[str, dict] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "env_key": "OPENAI_API_KEY",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "env_key": "DEEPSEEK_API_KEY",
    },
    "qwen": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "env_key": "DASHSCOPE_API_KEY",
    },
    "moonshot": {
        "base_url": "https://api.moonshot.cn/v1",
        "env_key": "MOONSHOT_API_KEY",
    },
    "kimi": {
        "base_url": "https://api.moonshot.cn/v1",
        "env_key": "MOONSHOT_API_KEY",
    },
    "glm": {
        "base_url": "https://open.bigmodel.cn/api/paas/v4",
        "env_key": "ZHIPUAI_API_KEY",
    },
    "yi": {
        "base_url": "https://api.lingyiwanwu.com/v1",
        "env_key": "YI_API_KEY",
    },
    "ollama": {
        # Local; Ollama accepts any (or no) key.
        "base_url": "http://localhost:11434/v1",
        "env_key": "OLLAMA_API_KEY",
    },
}


class OpenAICompatProvider(LLMProvider):
    """Wraps `openai.AsyncOpenAI` pointed at any compatible endpoint."""

    name = "openai_compat"

    def __init__(
        self,
        vendor: str,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> None:
        import openai

        preset = OPENAI_COMPAT_PRESETS.get(vendor)
        if preset is None and base_url is None:
            raise ProviderError(
                f"Unknown vendor '{vendor}' and no base_url provided. "
                f"Known vendors: {list(OPENAI_COMPAT_PRESETS)}"
            )

        url = base_url or (preset["base_url"] if preset else None)
        env_key = preset["env_key"] if preset else None

        key = api_key or (os.environ.get(env_key) if env_key else None)
        # Ollama allows a dummy key; others must have one.
        if not key and vendor != "ollama":
            raise ProviderError(
                f"API key not set for vendor '{vendor}' "
                f"(expected env {env_key or '<custom>'} or explicit api_key=...)"
            )

        self.vendor = vendor
        self._client: openai.AsyncOpenAI = openai.AsyncOpenAI(
            api_key=key or "sk-placeholder",
            base_url=url,
        )

    def supports_tools(self, model: str) -> bool:
        # Nearly every modern OpenAI-compatible model claims tool support.
        # We'll refine this per-vendor in Phase 2 as we hit real quirks.
        return True

    async def stream(
        self,
        messages: list[UnifiedMessage],
        model: str,
        system: str | None = None,
        tools: list[ToolSchema] | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> AsyncIterator[StreamChunk]:
        if tools:
            raise NotImplementedError(
                "OpenAICompatProvider: tool use is not implemented in Phase 1."
            )

        oai_messages = _to_openai_messages(messages, system=system)

        usage = TokenUsage()

        try:
            # The OpenAI SDK's typed overloads pin `model` to a closed Literal
            # set of OpenAI model ids, which we deliberately bypass to support
            # DeepSeek/Qwen/etc. Cast past the strict types.
            stream = await self._client.chat.completions.create(
                model=cast(Any, model),
                messages=cast(Any, oai_messages),
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True,
                stream_options={"include_usage": True},
            )
            async for chunk in stream:
                # Usage may arrive in a dedicated final chunk with empty choices.
                if getattr(chunk, "usage", None) is not None:
                    u = chunk.usage
                    usage.input_tokens = getattr(u, "prompt_tokens", 0) or 0
                    usage.output_tokens = getattr(u, "completion_tokens", 0) or 0

                choices = getattr(chunk, "choices", None) or []
                if not choices:
                    continue
                delta = choices[0].delta
                text = getattr(delta, "content", None)
                if text:
                    yield StreamChunk(type="text", text=text)
        except Exception as e:  # noqa: BLE001 — convert SDK failures to stream errors
            yield StreamChunk(type="error", error=f"{type(e).__name__}: {e}")
            return

        yield StreamChunk(type="done", usage=usage)


def _to_openai_messages(
    messages: list[UnifiedMessage], system: str | None
) -> list[dict]:
    """Convert unified messages to Chat Completions format.

    Prepends `system` as a system message if provided. Tool messages are
    deferred to Phase 2.
    """
    out: list[dict] = []
    if system:
        out.append({"role": "system", "content": system})

    for m in messages:
        if m.role == "tool":
            raise NotImplementedError("Tool role messages are handled in Phase 2.")
        if m.role == "system":
            out.append({"role": "system", "content": m.content or ""})
        elif m.role in ("user", "assistant"):
            out.append({"role": m.role, "content": m.content or ""})
        else:
            raise ProviderError(f"Unsupported role for OpenAI-compat: {m.role}")
    return out
