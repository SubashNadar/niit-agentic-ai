"""Token estimation for the context meter (STRATEGY.md §6 `done` event).

No tokenizer dependency is installed (tiktoken isn't in pyproject.toml, and
this project avoids adding dependencies whose install story is unproven in
this environment — see CLAUDE.md's guardrails-ai note). Uses the standard
~4-characters-per-token approximation for English text instead, applied
uniformly whether Azure OpenAI is configured or the offline fallback is
answering — real character counts of the actual query/context/answer, not a
flat per-exchange guess.
"""

_CHARS_PER_TOKEN = 4


def estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, len(text) // _CHARS_PER_TOKEN)
