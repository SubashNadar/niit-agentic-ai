# Langfuse Fix Update

Date: September 9, 2026

## Problem

Langfuse was already implemented, but the local Docker backend was not receiving its configuration. Questions were answered without sending traces to Langfuse.

## Changes made

- Updated `docker-compose.yml` to pass `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, and `LANGFUSE_HOST` to the backend.
- Copied those three settings from `src/backend/.env` into the root `.env`, which Docker Compose reads. Secret values are not included in this report.
- Recreated the Docker backend so it loaded the settings.
- Stopped the duplicate Python backend running on port 8000 so local requests consistently reach Docker.

No application Python code was changed for this fix. Uploaded documents and the database were preserved.

## Verification

- Langfuse authentication passed.
- A diagnostic trace was successfully exported from inside Docker.
- Backend and database health checks passed over both IPv4 and IPv6.
- You confirmed that Langfuse is now working.

## How to check it

1. Sign in to the application.
2. Ask a question that generates an answer from your document.
3. Refresh your Langfuse project's Tracing page.
4. Look for `synthesize-answer`.

The integration records generation input/output, model and available token usage, and a `faithfulness` score when citations are evaluated. Offline fallback, SQL-only, and clarification responses do not create this generation trace. Previous questions are not added retroactively.
