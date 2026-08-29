FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app

# Copy dependency manifests first so dependency layers cache independently of app code
# changes (rebuild only reinstalls deps when pyproject.toml/uv.lock actually change).
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project

COPY . .
RUN uv sync --frozen

EXPOSE 8000

# Render supplies $PORT at runtime; default to 8000 for local `docker run`. Migrations
# are NOT run here — Render runs them once via render.yaml's preDeployCommand, and local
# dev runs them via docker-compose.yml's command override, so this image's own CMD stays
# serve-only in both environments (avoids running migrations twice per deploy or racing
# across multiple instances).
CMD ["sh", "-c", "uv run uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
