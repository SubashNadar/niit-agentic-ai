"""Application settings loaded from the environment (and `.env` in local dev).

Only `DATABASE_URL` is required. The LLM/embedding API keys are intentionally optional —
every service that would use them (routing classifier Stage 2, the LLM client, the
embedding client) must check `settings.has_anthropic_key` / `settings.has_openai_key` and
fall back to a documented offline behavior rather than crash. See STRATEGY.md's routing
and generation sections and the constitution's "offline-safe by default" constraint.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://researchhub:researchhub@localhost:5432/researchhub"
    anthropic_api_key: str | None = None
    openai_api_key: str | None = None
    mcp_server_url: str | None = None

    # Routing confidence gate — STRATEGY.md §4: below this, force CLARIFY rather than
    # let the system silently guess on a route it isn't sure about.
    routing_confidence_gate: float = 0.6

    # Guardrails §5.3 relevance-floor threshold.
    relevance_floor_score: float = 0.35

    cors_allow_origins: list[str] = ["http://localhost:3000"]

    @property
    def has_anthropic_key(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def has_openai_key(self) -> bool:
        return bool(self.openai_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
