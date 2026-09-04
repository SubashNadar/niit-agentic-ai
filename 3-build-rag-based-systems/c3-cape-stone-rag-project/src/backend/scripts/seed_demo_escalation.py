"""Insert one guaranteed `pending` escalation row for demoing the human-handoff
reviewer UI (/escalations, /escalations/[id]) without depending on a live LLM call
happening to fail a guardrail — see DEMO_SCRIPT.md scenario 11.

Not a fixture for automated tests (those create/clean up their own rows — see
tests/backend/integration/test_escalations_router.py); this is a manual demo-prep
helper, same category as scripts/seed_dev_data.py.

Usage:
    cd src/backend && uv run python scripts/seed_demo_escalation.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.db.base import SessionLocal  # noqa: E402
from app.db.models.escalation import Escalation  # noqa: E402


def seed_demo_escalation() -> Escalation:
    db = SessionLocal()
    try:
        escalation = Escalation(
            conversation=[
                {
                    "role": "user",
                    "content": (
                        "How many papers cite FlashAttention and what did they say "
                        "about its IO-awareness numbers?"
                    ),
                }
            ],
            final_answer_attempt=(
                "Several papers cite FlashAttention for its IO-aware tiling approach, "
                "with roughly a 40% memory reduction reported across follow-up work."
            ),
            retrieved_sources=[
                {
                    "paper_id": 3,
                    "title": (
                        "FlashAttention: Fast and Memory-Efficient Exact Attention "
                        "with IO-Awareness"
                    ),
                    "score": 0.71,
                }
            ],
            failed_guardrails=["citation_grounding", "numeric_fidelity"],
            routing_trace={"route": "HYBRID", "confidence": 0.52},
            suggested_reviewer_expertise=[],
        )
        db.add(escalation)
        db.commit()
        db.refresh(escalation)
        print(f"Seeded pending escalation {escalation.escalation_id} — open /escalations to see it.")
        return escalation
    finally:
        db.close()


if __name__ == "__main__":
    seed_demo_escalation()
