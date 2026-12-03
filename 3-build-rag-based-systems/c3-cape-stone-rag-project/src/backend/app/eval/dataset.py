"""Labeled evaluation cases for `app/eval/harness.py`, hand-derived from the exact seed
data in `scripts/seed_dev_data.py` (mirroring `docs/requirements/sample_database_schema.sql`).

Every case is designed to hold regardless of whether Azure OpenAI is configured, EXCEPT
where noted — the grading/demo environment is zero-API-keys (see the same assumption in
`tests/backend/integration/test_query_hybrid_flow.py`), so routing cases are split by
`mode`:

- "any": Stage 1 regex short-circuits to SQL (heuristics.py), or the outcome only depends
  on the confidence gate forcing CLARIFY on a genuinely ambiguous query — stable whether
  routing Stage 2 is the real LLM classifier or the offline keyword fallback.
- "offline": the expected route depends on the exact offline keyword-heuristic classifier
  in `classifier.py`'s `_offline_classify` (used only when Azure OpenAI isn't configured).
  A real LLM classifier might legitimately produce a different, still-correct route for
  the same query, so `harness.evaluate_routing` skips these when Azure OpenAI *is*
  configured rather than counting them as failures.

Paper IDs below are insertion order from `seed_dev_data.PAPERS` (1-indexed, matching the
DB's serial `paper_id`):
1 Efficient Attention Mechanisms (2024, comparative survey of the other four's methods)
2 Attention Is All You Need (2017)
3 FlashAttention (2022)
4 Generating Long Sequences with Sparse Transformers (2019)
5 Transformers are RNNs / linear attention (2020)
6 BERT (2019)
"""

# --- Routing accuracy cases -------------------------------------------------------

ROUTING_CASES = [
    # "any" — Stage 1 regex heuristic, deterministic regardless of LLM config.
    {"query": "How many papers are in the corpus?", "expected_route": "SQL", "mode": "any"},
    {
        "query": "List all authors of the FlashAttention paper",
        "expected_route": "SQL",
        "mode": "any",
    },
    {
        "query": "What venue was FlashAttention published in?",
        "expected_route": "SQL",
        "mode": "any",
    },
    {"query": "Citation count for BERT", "expected_route": "SQL", "mode": "any"},
    {"query": "How many citations does BERT have?", "expected_route": "SQL", "mode": "any"},
    {"query": "Who wrote Attention Is All You Need?", "expected_route": "SQL", "mode": "any"},
    {
        "query": "What year was Sparse Transformers published?",
        "expected_route": "SQL",
        "mode": "any",
    },
    {"query": "List papers by Tri Dao", "expected_route": "SQL", "mode": "any"},
    # "offline" — depends on the offline keyword classifier's exact word lists.
    {
        "query": "Compare attention-efficiency approaches across these papers",
        "expected_route": "RAG",
        "mode": "offline",
    },
    {
        "query": "Explain how flash attention improves memory efficiency",
        "expected_route": "RAG",
        "mode": "offline",
    },
    {
        "query": "Compare methods published in 2022",
        "expected_route": "HYBRID",
        "mode": "offline",
    },
    {
        "query": "Summarize papers cited by the survey",
        "expected_route": "HYBRID",
        "mode": "offline",
    },
    {"query": "What's the weather today?", "expected_route": "CLARIFY", "mode": "offline"},
    {"query": "hi", "expected_route": "CLARIFY", "mode": "offline"},
]

# --- SQL-route answer correctness cases -------------------------------------------
# (query, required substring(s) that must appear in the returned answer text)

SQL_ANSWER_CASES = [
    {"query": "How many papers are in the corpus?", "expect_contains": ["6"]},
    {
        "query": "List all authors of the FlashAttention paper",
        "expect_contains": ["Tri Dao", "Daniel Y. Fu"],
    },
    {
        "query": "What venue was FlashAttention published in?",
        "expect_contains": ["Advances in Neural Information Processing Systems"],
    },
    {"query": "Citation count for BERT", "expect_contains": ["67821"]},
    {"query": "How many citations does BERT have?", "expect_contains": ["67821"]},
    {
        "query": "Who wrote Attention Is All You Need?",
        "expect_contains": ["Ashish Vaswani", "Noam Shazeer"],
    },
    {"query": "What year was Sparse Transformers published?", "expect_contains": ["2019"]},
    {"query": "List papers by Tri Dao", "expect_contains": ["FlashAttention"]},
]

# --- Retrieval accuracy cases ------------------------------------------------------
# Queries phrased against vocabulary that is close to unique to one seeded abstract
# (all six abstracts otherwise share heavy overlap — "attention", "transformer",
# "quadratic", "sequence" — so an unqualified query is not a fair retrieval test with
# only one abstract-chunk per paper seeded). `expected_top_paper_id` is the paper_id
# retrieval should rank first among the returned `sources`.

RETRIEVAL_CASES = [
    {
        "query": "Explain what wall-clock speedup means for approximate attention methods",
        "expected_top_paper_id": 3,  # FlashAttention
    },
    {
        "query": (
            "Explain sparse factorizations of the attention matrix with O(n sqrt(n)) complexity"
        ),
        "expected_top_paper_id": 4,  # Sparse Transformers
    },
    {
        "query": (
            "Explain the linear dot-product of kernel feature maps using associativity "
            "of matrix products"
        ),
        "expected_top_paper_id": 5,  # Transformers are RNNs / linear attention
    },
    {
        "query": (
            "Explain bidirectional encoder representations jointly conditioning on left "
            "and right context"
        ),
        "expected_top_paper_id": 6,  # BERT
    },
    {
        "query": "Explain the encoder decoder architecture based solely on attention mechanisms",
        "expected_top_paper_id": 2,  # Attention Is All You Need
    },
    {
        "query": (
            "Explain the comparative analysis of four attention mechanisms for "
            "transformer efficiency"
        ),
        "expected_top_paper_id": 1,  # Efficient Attention Mechanisms
    },
]

# --- Citation-grounding / guardrail-effectiveness cases -----------------------------
# Synthetic {claim, source_text} / {paper_id, retrieved_paper_ids} pairs exercising the
# three claim-level guardrails directly (no LLM/DB needed) — half designed to pass, half
# designed to fail, so the harness measures both "catches real problems" (catch rate) and
# "doesn't cry wolf on good answers" (false-positive rate). See constitution.md Principle
# II: a guardrail that never fails anything, or that flags everything, is equally useless.

CITATION_GROUNDING_CASES = [
    {
        "name": "grounded_claim",
        "claim": "The model achieves 92% accuracy on the benchmark.",
        "source_text": (
            "In our experiments the model achieves 92% accuracy on the benchmark dataset."
        ),
        "should_be_grounded": True,
    },
    {
        "name": "ungrounded_claim",
        "claim": "The model achieves 92% accuracy on the benchmark.",
        "source_text": "This section discusses unrelated preprocessing steps for image data.",
        "should_be_grounded": False,
    },
]

NUMERIC_FIDELITY_CASES = [
    {
        "name": "matching_number",
        "claim": "The model achieves 92% accuracy.",
        "source_text": "In our experiments the model achieves 92% accuracy on the benchmark.",
        "should_pass": True,
    },
    {
        "name": "fabricated_number",
        "claim": "The model achieves 99% accuracy.",
        "source_text": "In our experiments the model achieves 92% accuracy on the benchmark.",
        "should_pass": False,
    },
]

HALLUCINATED_SOURCE_CASES = [
    {
        "name": "real_source",
        "paper_id": 2,
        "retrieved_paper_ids": {1, 2, 3},
        "should_pass": True,
    },
    {
        "name": "hallucinated_source",
        "paper_id": 99,
        "retrieved_paper_ids": {1, 2, 3},
        "should_pass": False,
    },
]

# --- Latency cases ------------------------------------------------------------------
# One query per route family (SQL is deterministic/fast, RAG and HYBRID both invoke
# retrieval + generation) so the SLO is checked across the pipeline's actual latency
# range, not just its cheapest path. Reuses queries already labeled above rather than
# inventing a fourth case list to keep in sync.

LATENCY_CASES = [
    {"query": "How many papers are in the corpus?", "route_family": "SQL"},
    {"query": "Explain how flash attention improves memory efficiency", "route_family": "RAG"},
    {"query": "Compare methods published in 2022", "route_family": "HYBRID"},
]

# --- Cross-paper reasoning quality cases ---------------------------------------------
# Each query has no honest answer from a single paper's abstract alone — `rubric_points`
# names one distinguishing fact per source paper a genuinely synthesized answer must
# engage with (not just restate one paper and ignore the other). Needs a real generation
# call (see `evaluate_cross_paper_reasoning`'s docstring in harness.py for why this is
# the one eval metric that can't be a deterministic offline check) and a real LLM-judge
# call to score the resulting free text — both skipped, not failed, when Azure OpenAI
# isn't configured or the request didn't actually get a `full_ai` answer.

CROSS_PAPER_REASONING_CASES = [
    {
        "query": (
            "Compare how FlashAttention and the linear-attention paper each reduce the "
            "memory cost of self-attention."
        ),
        "rubric_points": [
            "FlashAttention reduces memory cost via an IO-aware/tiling technique that "
            "avoids materializing the full attention matrix",
            "The linear-attention paper (Transformers are RNNs) reduces the cost via a "
            "kernel feature-map approximation that makes attention linear rather than "
            "quadratic in sequence length",
        ],
    },
    {
        "query": (
            "What do BERT and the original Transformer paper share in their use of "
            "self-attention, and how does BERT's use of it differ?"
        ),
        "rubric_points": [
            "The original Transformer (Attention Is All You Need) introduced an "
            "encoder-decoder architecture based solely on attention, without "
            "recurrence or convolution",
            "BERT uses a bidirectional encoder that jointly conditions on both left "
            "and right context, unlike an autoregressive decoder",
        ],
    },
]
