import os

from dotenv import load_dotenv

# Load environment variables before importing service modules so module-level
# os.getenv(...) calls get the values instead of None.
load_dotenv()

from fastapi import FastAPI, Request, HTTPException

# slowapi is optional in dev environments. If it's not installed we provide
# lightweight no-op fallbacks so the app can still import and run. This
# lets users run the project without installing all optional deps, while
# still encouraging them to install `slowapi` for real rate limiting.
try:
    from slowapi import Limiter
    from slowapi.util import get_remote_address
    from slowapi.middleware import SlowAPIMiddleware
    from slowapi.errors import RateLimitExceeded
    _SLOWAPI_AVAILABLE = True
except Exception:
    _SLOWAPI_AVAILABLE = False

    class RateLimitExceeded(Exception):
        """Fallback RateLimit exception when slowapi is not installed."""
        pass

    def get_remote_address(request: Request):
        client = getattr(request, "client", None)
        return client.host if client else "unknown"

    import time
    import functools

    class Limiter:
        """A tiny in-memory rate limiter used when `slowapi` is not available.

        It supports the `.limit("N/period")` decorator where period is
        'minute' or 'second'. This is intentionally simple and suitable for
        tests and local development only.
        """

        def __init__(self, key_func=None):
            self.key_func = key_func or (lambda req: "global")
            # storage: key -> list[timestamp]
            self._storage: dict[str, list[float]] = {}

        def _parse_rate(self, rate: str):
            # rate example: "3/minute"
            try:
                count, per = rate.split("/")
                count = int(count)
                per = per.strip()
                if per.startswith("minute"):
                    seconds = 60
                elif per.startswith("second"):
                    seconds = 1
                else:
                    # default to seconds if unknown
                    seconds = 60
                return count, seconds
            except Exception:
                return 1, 60

        def limit(self, rate: str):
            count, window = self._parse_rate(rate)

            def decorator(func):
                if getattr(func, "_is_wrapped_by_limiter", False):
                    return func

                @functools.wraps(func)
                async def wrapper(*args, **kwargs):
                    # Expect Request to be the first positional argument
                    if len(args) > 0 and isinstance(args[0], Request):
                        request = args[0]
                    else:
                        request = kwargs.get("request")

                    key = self.key_func(request) if request is not None else "global"
                    now = time.time()
                    entries = self._storage.setdefault(key, [])

                    # purge old entries
                    while entries and entries[0] <= now - window:
                        entries.pop(0)

                    if len(entries) >= count:
                        raise RateLimitExceeded("Rate limit exceeded")

                    entries.append(now)

                    return await func(*args, **kwargs)

                wrapper._is_wrapped_by_limiter = True
                return wrapper

            return decorator

    class SlowAPIMiddleware:
        """A simple pass-through ASGI middleware used as a fallback so the
        application can add middleware regardless of whether `slowapi` is
        installed. It simply forwards the ASGI calls to the inner app.
        """

        def __init__(self, app):
            self.app = app

        async def __call__(self, scope, receive, send):
            await self.app(scope, receive, send)

from sse_starlette.sse import EventSourceResponse

from app.schemas import (
    ConceptRequest,
    TutorResponse
)

from app.services.cloud_model import (
    get_cloud_explanation
)

from app.services.local_model import (
    get_local_explanation
)

import asyncio


app = FastAPI(
    title="Study Buddy API",
    description="AI Tutor API using Gemini + Ollama",
    version="1.0.0"
)


# ---------------- RATE LIMITER ---------------- #

limiter = Limiter(
    key_func=get_remote_address
)

app.state.limiter = limiter

app.add_middleware(
    SlowAPIMiddleware
)


@app.exception_handler(RateLimitExceeded)
async def rate_limit_handler(request, exc):

    raise HTTPException(
        status_code=429,
        detail="Rate limit exceeded"
    )


# ---------------- ROOT ---------------- #

@app.get("/")
async def home():

    return {
        "message": "Study Buddy API Running"
    }


# ---------------- CLOUD MODEL ---------------- #

@app.post(
    "/explain",
    response_model=TutorResponse,
    tags=["Gemini Cloud"],
    summary="Explain a topic using the cloud model",
    description="Return a concise, level-appropriate explanation for the requested topic using the configured cloud model (Gemini)."
)
@limiter.limit("3/minute")
async def explain(
    request: Request,
    body: ConceptRequest
):

    try:

        explanation = get_cloud_explanation(
            body.topic,
            body.level
        )

        return TutorResponse(
            topic=body.topic,
            explanation=explanation,
            model_used="Gemini"
        )

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# ---------------- LOCAL MODEL ---------------- #

@app.post(
    "/personalize",
    response_model=TutorResponse,
    tags=["Ollama Local"],
    summary="Personalize an explanation using the local model",
    description="Generate a personalized and friendly explanation using the configured local model (Ollama)."
)
@limiter.limit("3/minute")
async def personalize(
    request: Request,
    body: ConceptRequest
):

    try:

        explanation = get_local_explanation(
            body.topic
        )

        return TutorResponse(
            topic=body.topic,
            explanation=explanation,
            model_used="Llama 3.1"
        )

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )


# ---------------- STREAMING ---------------- #

@app.post(
    "/explain/stream",
    tags=["Streaming"],
    summary="Stream an explanation token-by-token",
    description="Stream an explanation for the requested topic from the local model as a Server-Sent Events (SSE) stream."
)
@limiter.limit("3/minute")
async def stream_explanation(
    request: Request,
    body: ConceptRequest
):
    # Call the local model first so any synchronous errors are converted to
    # a proper HTTP 500 response before starting the SSE stream.
    try:
        explanation = get_local_explanation(
            body.topic
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to generate streaming explanation: {str(e)}"
        )

    async def event_generator():
        for word in explanation.split():
            yield f"data: {word}\n\n"
            await asyncio.sleep(0.1)

    return EventSourceResponse(event_generator())