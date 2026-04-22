"""Runtime configuration: default model, keys, paths.

Phase 1 keeps this small. File-based settings (`~/.pyclaude/settings.json`)
land in a later phase.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_MODEL = "claude-sonnet-4-6"


@dataclass
class AppConfig:
    model: str = DEFAULT_MODEL
    vendor: str | None = None
    api_key: str | None = None
    base_url: str | None = None

    @classmethod
    def from_env(cls) -> AppConfig:
        """Load defaults from environment variables.

        `PYCLAUDE_MODEL` overrides the default model. Individual vendor API
        keys are picked up per-provider inside `OpenAICompatProvider` /
        `AnthropicProvider`, so we don't duplicate that logic here.
        """
        return cls(model=os.environ.get("PYCLAUDE_MODEL", DEFAULT_MODEL))
