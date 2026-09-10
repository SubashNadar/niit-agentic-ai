"""FastAPI app factory: router registration, CORS, logging."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.core.logging import configure_logging
from app.routers import escalations, guards, health, papers, query, skills, uploads, usage


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()

    app = FastAPI(
        title="ResearchHub API",
        description="Academic-paper RAG system: intelligently-routed RAG/SQL/hybrid "
        "retrieval with citation-grounding guardrails and human handoff.",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        # Vercel preview deployments get a unique *.vercel.app subdomain per branch/PR —
        # an explicit origin list can't enumerate those in advance, so previews need the
        # regex match or CORS breaks silently on every preview URL.
        allow_origin_regex=r"https://.*\.vercel\.app",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(papers.router)
    app.include_router(query.router)
    app.include_router(escalations.router)
    app.include_router(uploads.router)
    app.include_router(skills.router)
    app.include_router(guards.router)
    app.include_router(usage.router)

    return app


app = create_app()
