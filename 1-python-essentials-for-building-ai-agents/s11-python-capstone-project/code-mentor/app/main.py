import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import os

from app import __version__
from app.config import clear_settings_cache, get_settings
from app.routes import feedback_router, mentor_router

clear_settings_cache()
settings = get_settings()
logging.basicConfig(level=settings.log_level)

app = FastAPI(
    title="Code Mentor",
    description=(
        "AI pair programmer API — explanations, debugging, improvements, "
        "and best-practice guidance for multi-language code."
    ),
    version=__version__,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(mentor_router)
app.include_router(feedback_router)

# Ensure static directory exists
os.makedirs("static", exist_ok=True)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def serve_ui():
    """Serve the web UI home page."""
    return FileResponse("static/index.html")


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "version": __version__,
        "gemini_configured": settings.gemini_enabled,
        "gemini_model": settings.gemini_model if settings.gemini_enabled else None,
        "ollama_url": settings.ollama_base_url if settings.ollama_enabled else None,
    }
