"""Backend settings read from the process environment."""

import os
from dataclasses import dataclass, field


class OpenAIConfigurationError(RuntimeError):
    """Required OpenAI settings are missing."""


@dataclass(frozen=True)
class OpenAISettings:
    api_key: str = field(repr=False)
    model: str

    @classmethod
    def from_environment(cls) -> "OpenAISettings":
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            raise OpenAIConfigurationError("Set OPENAI_API_KEY in your environment.")

        model = os.environ.get("OPENAI_MODEL", "").strip()
        if not model:
            raise OpenAIConfigurationError("Set OPENAI_MODEL to an OpenAI model your project can access.")

        return cls(api_key=api_key, model=model)
