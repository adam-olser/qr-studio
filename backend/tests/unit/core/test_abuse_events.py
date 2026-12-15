"""
Blocking an IP is reported to Webhook Lab without the address (it is personal data).
"""

from unittest.mock import patch

import pytest

from app.core.abuse_protection import AbuseMetrics, AdvancedRateLimiter


def test_blocking_emits_the_duration_but_not_the_ip():
    limiter = AdvancedRateLimiter()
    ip = "203.0.113.7"
    limiter.client_metrics[ip] = AbuseMetrics()

    with patch("app.core.abuse_protection.emit") as emit:
        for _ in range(2):  # low -> medium -> high: no block yet
            limiter._escalate_threat_level(ip, "burst_requests")
        emit.assert_not_called()
        limiter._escalate_threat_level(ip, "burst_requests")  # high -> critical: blocked

    emit.assert_called_once()
    event_type, data = emit.call_args.args
    assert event_type == "abuse.ip_blocked"
    assert data["reason"] == "burst_requests"
    assert isinstance(data["duration_s"], int)
    assert ip not in repr(data)


@pytest.mark.asyncio
async def test_a_rate_limited_request_emits_the_reason_and_route_but_not_the_ip():
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.core import abuse_protection as ap

    ip = "203.0.113.9"
    request = SimpleNamespace(
        url=SimpleNamespace(path="/api/v1/qr/generate"),
        headers={"X-Forwarded-For": ip},
        client=SimpleNamespace(host=ip),
    )
    denied = AsyncMock(return_value=(False, "QR generation rate limit exceeded", {}))
    with patch.object(ap.advanced_rate_limiter, "check_request", denied), patch.object(
        ap.advanced_rate_limiter, "record_error", AsyncMock()
    ), patch("app.core.abuse_protection.emit") as emit:
        allowed, response = await ap.check_abuse_protection(request)

    assert allowed is False and response.status_code == 429
    emit.assert_called_once_with(
        "abuse.rate_limited",
        {"reason": "QR generation rate limit exceeded", "route": "/api/v1/qr/generate"},
    )
    assert ip not in repr(emit.call_args)


def test_the_render_budget_comes_from_settings_and_stops_at_the_cap(monkeypatch):
    from app.core import abuse_protection as ap

    monkeypatch.setattr(ap.settings, "COST_HOURLY_QR_LIMIT", 2)
    guard = ap.CostProtection()

    assert guard.check_limits("qr_generations") == (True, "")
    assert guard.check_limits("qr_generations") == (True, "")
    allowed, reason = guard.check_limits("qr_generations")
    assert allowed is False and "Hourly limit" in reason
