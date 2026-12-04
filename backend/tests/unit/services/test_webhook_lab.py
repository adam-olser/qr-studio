"""
Webhook Lab event hook: fire-and-forget metadata events, never a risk to the request path.
"""

import asyncio
import json
import logging

import httpx
import pytest

from app.core.config import settings
from app.services import webhook_lab

INGEST_URL = "https://lab.example.org/api/v1/ingest/whk_secretingestkey"


@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setattr(settings, "WEBHOOK_LAB_INGEST_URL", INGEST_URL)


def recording_transport(status=202):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(status, json={"eventId": "e1"})

    return httpx.MockTransport(handler), seen


async def test_posts_type_and_metadata_as_json(enabled):
    transport, seen = recording_transport()

    ok = await webhook_lab.send_event(
        "qr.generated", {"style": "rounded", "size": 512}, transport=transport
    )

    assert ok is True
    assert len(seen) == 1
    assert str(seen[0].url) == INGEST_URL
    assert seen[0].headers["content-type"] == "application/json"
    assert json.loads(seen[0].content) == {
        "type": "qr.generated",
        "style": "rounded",
        "size": 512,
    }


async def test_does_nothing_without_a_url(monkeypatch):
    monkeypatch.setattr(settings, "WEBHOOK_LAB_INGEST_URL", "")
    transport, seen = recording_transport()

    assert await webhook_lab.send_event("qr.generated", {}, transport=transport) is False
    assert seen == []


async def test_a_rejected_event_is_a_false_not_an_exception(enabled):
    transport, _ = recording_transport(status=429)

    assert await webhook_lab.send_event("qr.generated", {}, transport=transport) is False


async def test_a_network_failure_never_raises(enabled):
    def boom(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no route", request=request)

    ok = await webhook_lab.send_event(
        "qr.generated", {}, transport=httpx.MockTransport(boom)
    )

    assert ok is False


async def test_the_ingest_key_never_reaches_the_logs(enabled, caplog):
    """The ingest URL is a capability; httpx logs request URLs at INFO unless told not to."""
    transport, _ = recording_transport()

    with caplog.at_level(logging.DEBUG):
        await webhook_lab.send_event("qr.generated", {}, transport=transport)
        failing = httpx.MockTransport(
            lambda request: (_ for _ in ()).throw(httpx.ConnectError("x", request=request))
        )
        await webhook_lab.send_event("qr.generated", {}, transport=failing)

    assert "whk_secretingestkey" not in caplog.text


async def test_emit_schedules_without_blocking_and_without_a_loop_it_is_a_noop(
    enabled, monkeypatch
):
    sent = []

    async def fake_send(event_type, data, **_):
        sent.append((event_type, data))
        return True

    monkeypatch.setattr(webhook_lab, "send_event", fake_send)

    webhook_lab.emit("abuse.ip_blocked", {"duration_s": 300})
    assert sent == []  # scheduled, not awaited inline
    await asyncio.sleep(0)
    assert sent == [("abuse.ip_blocked", {"duration_s": 300})]


def test_emit_outside_an_event_loop_does_not_raise(enabled):
    webhook_lab.emit("abuse.ip_blocked", {"duration_s": 300})
