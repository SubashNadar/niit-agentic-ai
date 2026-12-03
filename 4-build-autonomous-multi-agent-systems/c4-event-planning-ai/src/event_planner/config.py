"""Runtime settings, read from environment variables (see .env.example)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

DEV_JWT_SECRET = "dev-only-change-me"


def _split_csv(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    model_name: str = "anthropic:claude-sonnet-5-5"
    debug_mode: bool = False
    max_reflections: int = 2

    database_url: str = "sqlite:///./event_planner.db"

    jwt_secret: str = DEV_JWT_SECRET
    jwt_ttl_minutes: int = 60 * 24 * 7

    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None
    frontend_url: str = "http://localhost:5173"
    cors_origins: tuple[str, ...] = field(default=("http://localhost:5173",))

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def validate_for_production(self) -> None:
        """Refuse to start in production with development defaults."""
        if not self.is_production:
            return
        problems = []
        if self.jwt_secret == DEV_JWT_SECRET or len(self.jwt_secret) < 32:
            problems.append("JWT_SECRET must be set to a random string of at least 32 characters")
        if not self.stripe_secret_key or not self.stripe_webhook_secret:
            problems.append("STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET must be set")
        if self.database_url.startswith("sqlite"):
            problems.append("DATABASE_URL must point at Postgres in production")
        if problems:
            raise RuntimeError("Invalid production configuration: " + "; ".join(problems))

    @classmethod
    def from_env(cls) -> Settings:
        load_dotenv()
        return cls(
            environment=os.getenv("ENVIRONMENT", "development"),
            model_name=os.getenv("MODEL_NAME", cls.model_name),
            debug_mode=os.getenv("DEBUG_MODE", "false").strip().lower() in {"1", "true", "yes", "on"},
            max_reflections=int(os.getenv("MAX_REFLECTIONS", "2")),
            database_url=os.getenv("DATABASE_URL", cls.database_url),
            jwt_secret=os.getenv("JWT_SECRET", DEV_JWT_SECRET),
            jwt_ttl_minutes=int(os.getenv("JWT_TTL_MINUTES", str(60 * 24 * 7))),
            stripe_secret_key=os.getenv("STRIPE_SECRET_KEY") or None,
            stripe_webhook_secret=os.getenv("STRIPE_WEBHOOK_SECRET") or None,
            frontend_url=os.getenv("FRONTEND_URL", "http://localhost:5173"),
            cors_origins=_split_csv(os.getenv("CORS_ORIGINS", "http://localhost:5173")),
        )
