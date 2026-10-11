"""Chat model factory.

Returns None when the provider's API key is missing. Callers then use the
deterministic heuristics, so the planner runs offline and in tests.
"""

from __future__ import annotations

import os

from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel

from .config import Settings

_KEY_FOR_PROVIDER = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}


def get_llm(settings: Settings | None = None) -> BaseChatModel | None:
    settings = settings or Settings.from_env()
    model = settings.model_name if ":" in settings.model_name else f"anthropic:{settings.model_name}"
    provider = model.split(":", 1)[0]
    key_name = _KEY_FOR_PROVIDER.get(provider)
    if key_name is None or not os.getenv(key_name):
        return None
    return init_chat_model(model)
