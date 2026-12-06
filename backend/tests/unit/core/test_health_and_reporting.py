"""
The health probe is never limited (a 429 there makes Render restart a healthy
service), and every rejection or server error the app produces is reported.
"""

from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.error_handlers import setup_error_handlers
from app.core.security import RateLimiter, SecurityMiddleware


def make_app(limit: int) -> FastAPI:
    app = FastAPI()
    app.state.settings = type("S", (), {"ENV": "test"})()
    setup_error_handlers(app)
    app.add_middleware(
        SecurityMiddleware, rate_limiter=RateLimiter(max_requests=limit, window_seconds=60)
    )

    @app.get("/health/")
    def health():
        return {"status": "ok"}

    @app.get("/other")
    def other():
        return {"ok": True}

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret detail")

    return app


def test_health_is_never_rate_limited_but_other_routes_are_and_it_is_reported():
    client = TestClient(make_app(limit=2))

    with patch("app.core.security.emit") as emit:
        assert [client.get("/health/").status_code for _ in range(10)] == [200] * 10
        emit.assert_not_called()

        codes = [client.get("/other").status_code for _ in range(4)]

    assert codes == [200, 200, 429, 429]
    emit.assert_called_with(
        "abuse.rate_limited", {"reason": "Rate limit exceeded", "route": "/other"}
    )


def test_an_unhandled_error_is_reported_with_route_and_class_only():
    client = TestClient(make_app(limit=100), raise_server_exceptions=False)

    with patch("app.core.error_handlers.emit") as emit:
        response = client.get("/boom")

    assert response.status_code == 500
    emit.assert_called_once_with(
        "http.server_error", {"status": 500, "route": "/boom", "error": "RuntimeError"}
    )
    assert "secret detail" not in repr(emit.call_args)
