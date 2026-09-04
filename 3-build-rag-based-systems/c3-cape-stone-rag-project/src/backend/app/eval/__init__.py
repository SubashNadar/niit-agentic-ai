"""Performance evaluation harness (README "Performance Evaluation" deliverable /
STRATEGY.md §7's "ragas/langfuse harness scoring retrieval accuracy, citation
correctness, routing accuracy").

A dependency-light, offline-safe custom harness rather than ragas/langfuse themselves —
consistent with this project's existing pattern of swapping a heavy/fragile dependency
for a lightweight equivalent when the heavy one doesn't fit the "runs with zero API keys,
installs cleanly everywhere" constraint (see `schema_guardrail.py`'s `guardrails-ai` note).
Scores the same three things STRATEGY.md names — routing accuracy, retrieval accuracy,
citation/guardrail correctness — against the seeded 6-paper corpus, entirely against real
pipeline code (no mocks), and works whether or not Azure OpenAI is configured. Revisit
swapping in ragas/langfuse if this ever needs a broader metric surface than this covers.

See `app/eval/dataset.py` for the labeled cases and `app/eval/harness.py` for the scorers.
`scripts/run_eval.py` is the human-readable CLI entry point; `tests/backend/test_eval_harness.py`
and `tests/backend/integration/test_eval_harness_e2e.py` gate these as real regression tests.
"""
