import time

import pytest

from app.main import Limiter, SlowAPIMiddleware, RateLimitExceeded

import app.services.cloud_model as cloud
import app.services.local_model as local


def test_limiter_allows_under_limit():
    limiter = Limiter()

    @limiter.limit("2/second")
    async def handler(req=None):
        return "ok"

    import asyncio

    # call twice quickly
    assert asyncio.run(handler()) == "ok"
    assert asyncio.run(handler()) == "ok"


def test_limiter_blocks_over_limit():
    limiter = Limiter()

    @limiter.limit("1/second")
    async def handler(req=None):
        return "ok"

    import asyncio

    assert asyncio.run(handler()) == "ok"

    with pytest.raises(RateLimitExceeded):
        asyncio.run(handler())


def test_slowapi_middleware_callable():
    # ensure the fallback middleware is an ASGI callable
    async def app(scope, receive, send):
        await send({"type": "http.response.start", "status": 200})

    mw = SlowAPIMiddleware(app)

    async def fake_receive():
        return {}

    async def fake_send(msg):
        pass

    import asyncio
    asyncio.run(mw({"type": "http"}, fake_receive, fake_send))


def test_cloud_placeholder_when_no_model():
    # Ensure placeholder branch returns a string when MODEL is empty
    prev_model = cloud.MODEL
    cloud.MODEL = ""
    res = cloud.get_cloud_explanation("Recursion", "beginner")
    assert isinstance(res, str)
    cloud.MODEL = prev_model


def test_local_placeholder_when_no_model():
    prev = local.MODEL
    local.MODEL = ""
    res = local.get_local_explanation("Recursion")
    assert isinstance(res, str)
    local.MODEL = prev
