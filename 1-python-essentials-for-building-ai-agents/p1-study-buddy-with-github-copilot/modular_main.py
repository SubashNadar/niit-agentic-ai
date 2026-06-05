"""Modular FastAPI entry point with routes separated from service logic."""

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import APIError
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.schemas import ConceptRequest, ExplanationResponse
from db.db_operations import create_tables
from llm_app_service import llm_service

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address)

app = FastAPI(
    title="AI Tutor API",
    description="AI Tutor with Cloud Models",
    version="2.0.0",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    """Ensure database tables exist when the modular app starts."""
    create_tables()


@app.post(
    "/explain",
    response_model=ExplanationResponse,
    tags=["Explanations"],
    summary="Get Factual Explanation",
    responses={
        200: {"description": "Successful explanation"},
        429: {"description": "Rate limit exceeded"},
        500: {"description": "Internal server error"},
    },
)
@limiter.limit("2/minute")
def get_explanation(request: Request, concept_request: ConceptRequest):
    """Return a generated explanation for the requested concept."""
    try:
        return llm_service.get_explanation(concept_request)
    except APIError as e:
        logger.error("API Error while processing explanation request: %s", e)
        raise HTTPException(
            status_code=500,
            detail={"error": "API Error", "message": str(e)},
        ) from e
    except Exception as e:
        logger.error("Internal Error while processing explanation request: %s", e)
        raise HTTPException(
            status_code=500,
            detail={"error": "Internal Error", "message": str(e)},
        ) from e


@app.post(
    "/explain/stream",
    tags=["Explanations"],
    summary="Get Streaming Explanation",
    responses={
        200: {"description": "Streaming explanation"},
        429: {"description": "Rate limit exceeded"},
        500: {"description": "Internal server error"},
    },
)
@limiter.limit("2/minute")
def get_explanation_stream(request: Request, concept_request: ConceptRequest):
    """Stream explanation chunks as Server-Sent Events."""
    return StreamingResponse(
        llm_service.stream_explanation(concept_request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/", tags=["System"], summary="API Information")
def root():
    """Return API metadata and available endpoints."""
    return {
        "name": "AI Tutor API",
        "version": "2.0.0",
        "description": "Personalized Learning with Cloud AI Models",
        "documentation": {
            "interactive": "/docs",
            "redoc": "/redoc",
        },
        "endpoints": {
            "explain": "/explain",
            "explain/stream": "/explain/stream",
        },
    }
