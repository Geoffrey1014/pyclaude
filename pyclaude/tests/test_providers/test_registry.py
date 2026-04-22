"""Registry routing tests. We only verify which provider class is chosen
and what `model_id` is forwarded — SDK construction is mocked out via
environment variables so no network happens.
"""

from __future__ import annotations

import pytest

from pyclaude.providers.anthropic_provider import AnthropicProvider
from pyclaude.providers.base import ProviderError
from pyclaude.providers.openai_compat import OpenAICompatProvider
from pyclaude.providers.registry import list_known_models, resolve


@pytest.fixture(autouse=True)
def _keys(monkeypatch):
    """Provide dummy keys so provider __init__ doesn't raise."""
    for k in (
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "DEEPSEEK_API_KEY",
        "DASHSCOPE_API_KEY",
        "MOONSHOT_API_KEY",
        "ZHIPUAI_API_KEY",
        "YI_API_KEY",
    ):
        monkeypatch.setenv(k, "sk-test")


def test_claude_prefix_routes_to_anthropic():
    r = resolve("claude-sonnet-4-6")
    assert isinstance(r.provider, AnthropicProvider)
    assert r.model_id == "claude-sonnet-4-6"


def test_deepseek_prefix_routes_to_openai_compat():
    r = resolve("deepseek-chat")
    assert isinstance(r.provider, OpenAICompatProvider)
    assert r.provider.vendor == "deepseek"
    assert r.model_id == "deepseek-chat"


def test_qwen_prefix_routes_to_qwen_vendor():
    r = resolve("qwen-plus")
    assert isinstance(r.provider, OpenAICompatProvider)
    assert r.provider.vendor == "qwen"


def test_moonshot_prefix_routes_to_moonshot_vendor():
    r = resolve("moonshot-v1-128k")
    assert r.provider.vendor == "moonshot"  # type: ignore[attr-defined]


def test_gpt_prefix_routes_to_openai_vendor():
    r = resolve("gpt-4o-mini")
    assert r.provider.vendor == "openai"  # type: ignore[attr-defined]


def test_o3_prefix_routes_to_openai_vendor():
    r = resolve("o3-mini")
    assert r.provider.vendor == "openai"  # type: ignore[attr-defined]


def test_glm_prefix_routes_to_glm_vendor():
    r = resolve("glm-4-plus")
    assert r.provider.vendor == "glm"  # type: ignore[attr-defined]


def test_yi_prefix_routes_to_yi_vendor():
    r = resolve("yi-large")
    assert r.provider.vendor == "yi"  # type: ignore[attr-defined]


def test_ollama_prefix_syntax_strips_prefix(monkeypatch):
    # Ollama doesn't require a key, but we want the vendor:model syntax path.
    r = resolve("ollama:llama3.1")
    assert isinstance(r.provider, OpenAICompatProvider)
    assert r.provider.vendor == "ollama"
    # The model id sent to the server should NOT include the vendor prefix
    assert r.model_id == "llama3.1"


def test_explicit_vendor_override():
    # A model name that doesn't match any prefix — explicit vendor rescues it.
    r = resolve("my-private-model", vendor="deepseek")
    assert r.provider.vendor == "deepseek"  # type: ignore[attr-defined]
    assert r.model_id == "my-private-model"


def test_unknown_model_without_vendor_raises():
    with pytest.raises(ProviderError, match="Cannot infer provider"):
        resolve("mystery-model")


def test_empty_model_raises():
    with pytest.raises(ProviderError, match="required"):
        resolve("")


def test_anthropic_prefix_syntax():
    r = resolve("anthropic:claude-haiku-4-5-20251001")
    assert isinstance(r.provider, AnthropicProvider)
    assert r.model_id == "claude-haiku-4-5-20251001"


def test_list_known_models_has_expected_vendors():
    known = list_known_models()
    assert "anthropic" in known
    assert "deepseek" in known
    assert any("claude" in m for m in known["anthropic"])
