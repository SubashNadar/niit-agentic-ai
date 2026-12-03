"""Performance evaluation harness (README "Performance Evaluation" deliverable /
STRATEGY.md §7's "harness scoring retrieval accuracy, citation correctness, routing
accuracy").

A dependency-light, offline-safe custom harness rather than `ragas` — consistent with this
project's existing pattern of swapping a heavy/fragile dependency for a lightweight
equivalent when the heavy one doesn't fit the "runs with zero API keys, installs cleanly
everywhere" constraint (see `schema_guardrail.py`'s `guardrails-ai` note). Scores the same
three things STRATEGY.md names — routing accuracy, retrieval accuracy, citation/guardrail
correctness — against the seeded 6-paper corpus, entirely against real pipeline code (no
mocks), and works whether or not Azure OpenAI is configured. Revisit swapping in `ragas` if
this ever needs a broader metric surface than this covers.

Langfuse (constitution.md Principle VIII, v1.3.0) is a separate, complementary concern:
production tracing/cost/faithfulness-reporting for the live generation path
(`app/core/observability.py`), not a replacement for this offline-safe regression harness
— it requires live API credentials and network access, which this harness deliberately
does not.

See `app/eval/dataset.py` for the labeled cases and `app/eval/harness.py` for the scorers.
`scripts/run_eval.py` is the human-readable CLI entry point; `tests/backend/test_eval_harness.py`
and `tests/backend/integration/test_eval_harness_e2e.py` gate these as real regression tests.
"""
