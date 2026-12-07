"""The admin API stays shut while its token is a placeholder, and compares in constant time."""

from fastapi.testclient import TestClient

from app.core.config import settings


def get(client: TestClient, token: str):
    return client.get("/admin/stats", headers={"Authorization": f"Bearer {token}"})


def test_placeholder_token_does_not_open_the_admin_api(test_client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_TOKEN", "change-this-admin-token-in-render-dashboard")
    assert get(test_client, "change-this-admin-token-in-render-dashboard").status_code == 503


def test_a_real_token_works_and_a_wrong_one_does_not(test_client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "ADMIN_TOKEN", "s3cret-value")
    assert get(test_client, "s3cret-value").status_code == 200
    assert get(test_client, "wrong").status_code == 401
