"""LLM provider implementations.

All providers conform to `LLMProvider` (see `base.py`) so the engine and
tools stay vendor-agnostic. Use `registry.resolve()` to pick a provider
from a model name string.
"""

from pyclaude.providers.base import LLMProvider, ProviderError
from pyclaude.providers.registry import resolve

__all__ = ["LLMProvider", "ProviderError", "resolve"]
