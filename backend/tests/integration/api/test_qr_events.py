"""
The QR endpoint reports metadata to Webhook Lab, never the encoded URL.
"""

from unittest.mock import patch

from fastapi.testclient import TestClient

FORM = {
    "url": "https://private-customer.example.com/secret-path?token=abc",
    "size": "512",
    "style": "rounded",
    "dark_color": "#000000",
    "light_color": "#FFFFFF",
    "ec_level": "M",
}


def test_generate_emits_qr_generated_with_metadata_only(test_client: TestClient):
    with patch("app.api.qr.emit") as emit:
        response = test_client.post("/api/v1/qr/generate-form", data=FORM)

    assert response.status_code == 200
    emit.assert_called_once()
    event_type, data = emit.call_args.args
    assert event_type == "qr.generated"
    assert data["style"] == "rounded"
    assert data["size"] == 512
    assert data["has_logo"] is False
    assert isinstance(data["cache_hit"], bool)
    assert "private-customer" not in repr(data)  # the encoded URL is user data


def test_a_failed_request_emits_nothing(test_client: TestClient):
    with patch("app.api.qr.emit") as emit:
        response = test_client.post("/api/v1/qr/generate-form", data={**FORM, "size": "1"})

    assert response.status_code >= 400
    emit.assert_not_called()


def test_a_server_side_failure_emits_qr_failed_without_the_url_or_message(test_client: TestClient):
    boom = RuntimeError("could not draw https://private-customer.example.com/secret-path")
    with patch("app.api.qr.emit") as emit, patch(
        "app.api.qr.qr_service.generate_qr_with_logo", side_effect=boom
    ), patch("app.api.qr.qr_cache.get_qr_code", return_value=None):
        response = test_client.post("/api/v1/qr/generate-form", data=FORM)

    assert response.status_code >= 500
    emit.assert_called_once()
    event_type, data = emit.call_args.args
    assert event_type == "qr.failed"
    assert data == {"error": "RuntimeError", "style": "rounded", "size": 512}
