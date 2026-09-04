"""DB-free tests for the citation-grounding guardrail (STRATEGY.md §5.7)."""

from app.config import Settings
from app.schemas.query import CitationStatus
from app.services.generation.synthesizer import CitationDraft
from app.services.guardrails.citation_grounding import verify_citations


def _draft(claim: str, source_text: str, node_id: str = "n1", paper_id: int = 1) -> CitationDraft:
    return CitationDraft(claim=claim, node_id=node_id, paper_id=paper_id, source_text=source_text)


def test_offline_fallback_confirms_grounded_claim_without_settings() -> None:
    draft = _draft(
        "The model achieves 92% accuracy.",
        "In our experiments the model achieves 92% accuracy on the benchmark.",
    )

    verified = verify_citations([draft])

    assert verified[0].status == CitationStatus.confirmed


def test_offline_fallback_flags_ungrounded_claim_without_settings() -> None:
    draft = _draft(
        "The model achieves 92% accuracy.",
        "This section discusses unrelated preprocessing steps for image data.",
    )

    verified = verify_citations([draft])

    assert verified[0].status == CitationStatus.unverified


def test_offline_fallback_used_when_azure_openai_not_configured() -> None:
    draft = _draft("A claim.", "A claim is supported here.")

    # Explicit None fields, not a bare Settings() — a developer's local .env may have
    # real Azure OpenAI credentials configured, which a bare Settings() would pick up
    # and silently make this a live-API-call test instead of the offline path it's
    # meant to exercise.
    verified = verify_citations(
        [draft], Settings(azure_openai_api_key=None, azure_openai_endpoint=None)
    )

    assert verified[0].status == CitationStatus.confirmed


def test_llm_judge_used_when_azure_openai_configured(monkeypatch) -> None:
    drafts = [
        _draft("Claim one.", "unrelated text", node_id="n1"),
        _draft("Claim two.", "unrelated text", node_id="n2"),
    ]

    def fake_verdicts(citations: list[CitationDraft], settings: Settings) -> list[bool]:
        assert len(citations) == 2
        return [True, False]

    monkeypatch.setattr(
        "app.services.guardrails.citation_grounding._llm_judge_verdicts", fake_verdicts
    )

    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )
    verified = verify_citations(drafts, settings)

    assert verified[0].status == CitationStatus.confirmed
    assert verified[1].status == CitationStatus.unverified


def test_falls_back_to_offline_check_when_llm_judge_fails(monkeypatch) -> None:
    draft = _draft(
        "The model achieves 92% accuracy.",
        "In our experiments the model achieves 92% accuracy on the benchmark.",
    )

    def broken_verdicts(citations: list[CitationDraft], settings: Settings) -> list[bool]:
        raise ValueError("malformed judge response")

    monkeypatch.setattr(
        "app.services.guardrails.citation_grounding._llm_judge_verdicts", broken_verdicts
    )

    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )
    verified = verify_citations([draft], settings)

    # Falls back to the deterministic overlap check rather than dropping/skipping
    # verification (constitution.md Principle II: never bypassed for latency).
    assert verified[0].status == CitationStatus.confirmed


def test_no_citations_short_circuits_without_calling_llm_judge(monkeypatch) -> None:
    def unexpected_call(citations: list[CitationDraft], settings: Settings) -> list[bool]:
        raise AssertionError("should not be called for an empty citation list")

    monkeypatch.setattr(
        "app.services.guardrails.citation_grounding._llm_judge_verdicts", unexpected_call
    )

    settings = Settings(
        azure_openai_api_key="test-key", azure_openai_endpoint="https://example.openai.azure.com"
    )

    assert verify_citations([], settings) == []
