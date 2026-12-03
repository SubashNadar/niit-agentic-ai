"""Push ResearchHub's generation system prompt into Langfuse Prompt Management, so
`app/core/observability.get_prompt()` starts serving it from Langfuse (label
"production") instead of the local hardcoded fallback in
`app/services/generation/llm_client.py`.

Not required for the app to run — see that module's docstring: an unset/unreachable
Langfuse, or a missing prompt, always falls back to the local constant, never breaks
generation (constitution.md Principle VIII). This script is what makes the *real*
Langfuse path active instead of always hitting that fallback.

Prerequisite: LANGFUSE_PUBLIC_KEY/LANGFUSE_SECRET_KEY (and LANGFUSE_HOST if
self-hosting) set in src/backend/.env — get these from your Langfuse project's
Settings > API Keys page.

Usage:
    cd src/backend && uv run python scripts/seed_langfuse_prompt.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.services.generation.llm_client import (  # noqa: E402
    _SYSTEM_PROMPT,
    _SYSTEM_PROMPT_NAME,
)


def seed_langfuse_prompt() -> None:
    settings = get_settings()
    if not settings.has_langfuse:
        print(
            "LANGFUSE_PUBLIC_KEY/LANGFUSE_SECRET_KEY are not set in src/backend/.env — "
            "nothing to do. Set them first (see this script's docstring), then re-run."
        )
        return

    from langfuse import Langfuse

    client = Langfuse(
        public_key=settings.langfuse_public_key,
        secret_key=settings.langfuse_secret_key,
        host=settings.langfuse_host,
    )
    client.create_prompt(
        name=_SYSTEM_PROMPT_NAME,
        prompt=_SYSTEM_PROMPT,
        type="text",
        labels=["production"],
    )
    print(
        f"Pushed prompt '{_SYSTEM_PROMPT_NAME}' to Langfuse ({settings.langfuse_host}), "
        "labeled 'production'. The next generation call will fetch it from there."
    )


if __name__ == "__main__":
    seed_langfuse_prompt()
