"""
The encoded text is never logged (CLAUDE.md, docs/rules.md). Each test sends a
distinctive URL and checks that no log record carries it, in its message or in
its `extra` fields.
"""

import logging

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.core.error_handlers import generic_exception_handler
from app.main import app

SECRET = "https://example.com/very-private-token-5f3a9c"


def _leaks(caplog: pytest.LogCaptureFixture) -> list[str]:
    return [
        r.getMessage()
        for r in caplog.records
        if SECRET in r.getMessage() or any(SECRET in str(v) for v in vars(r).values())
    ]


def test_generate_form_does_not_log_the_url(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG)

    response = test_client.post(
        "/api/v1/qr/generate-form", data={"url": SECRET, "size": "256"}
    )

    assert response.status_code == 200
    assert _leaks(caplog) == []


def test_validate_url_does_not_log_the_url(
    test_client: TestClient, caplog: pytest.LogCaptureFixture
):
    caplog.set_level(logging.DEBUG)

    response = test_client.get("/api/v1/qr/validate-url", params={"url": SECRET})

    assert response.status_code == 200
    assert _leaks(caplog) == []


async def test_server_error_log_omits_the_query_string(caplog: pytest.LogCaptureFixture):
    caplog.set_level(logging.DEBUG)
    request = Request(
        {
            "type": "http",
            "method": "GET",
            "scheme": "http",
            "server": ("test", 80),
            "path": "/api/v1/qr/validate-url",
            "query_string": f"url={SECRET}".encode(),
            "headers": [],
            "app": app,
        }
    )

    response = await generic_exception_handler(request, RuntimeError("boom"))

    assert response.status_code == 500
    assert _leaks(caplog) == []
