"""Application settings loaded from the environment (and `.env` in local dev).

Only `DATABASE_URL` is required. The Azure OpenAI credentials are intentionally optional —
every service that would use them (routing classifier Stage 2, the LLM client, the
embedding client) must check `settings.has_azure_openai` and fall back to a documented
offline behavior rather than crash. See STRATEGY.md's routing and generation sections and
the constitution's "offline-safe by default" constraint.

One Azure OpenAI resource hosts both the chat and embedding deployments (same endpoint/key,
distinct deployment names) — see src/backend/.env.example.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://researchhub:researchhub@localhost:5432/researchhub"
    azure_openai_api_key: str | None = None
    azure_openai_endpoint: str | None = None
    azure_openai_api_version: str = "2024-06-01"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"
    azure_openai_chat_deployment: str = "gpt-4o-mini"

    # External academic API integration (STRATEGY.md §7's other named MCP use case —
    # escalation notification is the separate, already-built
    # app/services/integrations/notifications.py). Optional/offline-safe like every
    # other integration here: unset means app/services/integrations/mcp_client.py never
    # makes a network call and GET /api/v1/papers/{paper_id} simply omits live
    # citation-graph data. Set to Semantic Scholar's public Graph API base URL
    # (https://api.semanticscholar.org/graph/v1) to enable it; MCP_API_KEY is optional
    # (raises Semantic Scholar's unauthenticated rate limit, not required to use it).
    mcp_server_url: str | None = None
    mcp_api_key: str | None = None
    mcp_timeout_seconds: float = 5.0

    # Escalation notification (STRATEGY.md §7) — optional, like every other external
    # integration in this file. Unset means escalations are still created and queued,
    # just silently (no reviewer gets pinged); set it to a Slack Incoming Webhook URL
    # to have app/services/integrations/notifications.py post there instead.
    slack_escalation_webhook_url: str | None = None
    notification_timeout_seconds: float = 3.0

    # Jira issue creation on escalation — same optional shape as the Slack webhook above,
    # a second STRATEGY.md §7 handoff channel rather than a replacement for it. Unset
    # `JIRA_BASE_URL` (or any of the other three) means escalations are still created and
    # queued, just without a ticket filed; set all four to have
    # app/services/integrations/jira_client.py file one via the Jira Cloud REST API.
    # JIRA_API_TOKEN pairs with JIRA_EMAIL over HTTP Basic Auth — Jira Cloud's documented
    # scheme for personal API tokens (https://id.atlassian.com/manage-profile/security/api-tokens),
    # not OAuth.
    jira_base_url: str | None = None
    jira_email: str | None = None
    jira_api_token: str | None = None
    jira_project_key: str | None = None
    jira_issue_type: str = "Task"
    jira_timeout_seconds: float = 5.0

    reranker_provider: str | None = None
    reranker_api_key: str | None = None
    reranker_model: str = "rerank-v3.5"
    reranker_timeout_seconds: float = 3.0
    upload_processing_backend: str = "background"

    # GROBID structural PDF parsing (STRATEGY.md §1) — optional/offline-safe like every
    # other integration here. Unset means upload_pipeline.py never calls out to GROBID
    # at all and uses its existing PyMuPDF/pdfplumber path unconditionally; set it to a
    # running GROBID instance's base URL (e.g. http://localhost:8070, or
    # http://grobid:8070 inside docker-compose's `ingestion` profile) to make GROBID the
    # primary parser, with the same PyMuPDF/pdfplumber path as its fallback on failure.
    grobid_url: str | None = None
    grobid_timeout_seconds: float = 60.0

    # Auth0 — specs/003-auth0-access-tier. Optional, like the Azure OpenAI settings
    # above: unset means the AI-access gate stays dormant and every request uses the
    # offline fallback (constitution.md Principle VII). No client-secret field here —
    # JWKS-based RS256 token verification never needs one.
    auth0_domain: str | None = None
    auth0_audience: str | None = None
    auth0_required_permission: str = "access:llm"
    auth0_jwks_timeout_seconds: float = 3.0

    # Langfuse observability (STRATEGY.md §8, constitution.md Principle VIII) — optional,
    # like every other integration in this file. Unset means app/core/observability.py's
    # tracing/prompt-fetch/scoring calls are all no-ops and generation is unaffected;
    # set LANGFUSE_PUBLIC_KEY/LANGFUSE_SECRET_KEY (self-host or cloud.langfuse.com) to
    # enable tracing + cost tracking + faithfulness score reporting for the live
    # generation path.
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    # Routing confidence gate — STRATEGY.md §4: below this, force CLARIFY rather than
    # let the system silently guess on a route it isn't sure about.
    routing_confidence_gate: float = 0.6

    # Guardrails §5.3 relevance-floor threshold.
    relevance_floor_score: float = 0.35

    cors_allow_origins: list[str] = ["http://localhost:3000"]

    @property
    def has_azure_openai(self) -> bool:
        return bool(self.azure_openai_api_key and self.azure_openai_endpoint)

    @property
    def has_auth0(self) -> bool:
        return bool(self.auth0_domain and self.auth0_audience)

    @property
    def has_model_reranker(self) -> bool:
        return bool(self.reranker_provider and self.reranker_api_key)

    @property
    def has_slack_notifications(self) -> bool:
        return bool(self.slack_escalation_webhook_url)

    @property
    def has_jira(self) -> bool:
        return bool(
            self.jira_base_url and self.jira_email and self.jira_api_token and self.jira_project_key
        )

    @property
    def has_grobid(self) -> bool:
        return bool(self.grobid_url)

    @property
    def has_mcp_academic_api(self) -> bool:
        return bool(self.mcp_server_url)

    @property
    def has_langfuse(self) -> bool:
        return bool(self.langfuse_public_key and self.langfuse_secret_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def scoped_settings(settings: Settings, ai_permission: bool) -> Settings:
    """specs/003-auth0-access-tier, research.md item 1: when `ai_permission` is
    False, return a *new* Settings instance with the Azure OpenAI fields cleared, so
    every `settings.has_azure_openai`-gated call site (classifier.py, embeddings.py,
    llm_client.py) falls back to its existing, already-tested offline behavior —
    unchanged code, just a different settings object. Never mutates the cached
    `get_settings()` singleton (that would leak across concurrent requests).
    """
    if ai_permission:
        return settings
    return settings.model_copy(
        update={"azure_openai_api_key": None, "azure_openai_endpoint": None}
    )
