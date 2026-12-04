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
