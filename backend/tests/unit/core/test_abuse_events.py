"""
Blocking an IP is reported to Webhook Lab without the address (it is personal data).
"""

from unittest.mock import patch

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
