import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings, settings
from app.main import app
from app.usage_limits import consume


@pytest.fixture
def hosted_auth(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "app_access_password", "presentation-password-123")
    monkeypatch.setattr(settings, "app_auth_signing_secret", "test-only-signing-secret-0123456789abcdef")
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "auth-test.db"))
    monkeypatch.setattr(settings, "auth_login_attempts", 5)
    monkeypatch.setattr(settings, "auth_login_window_seconds", 900)
    monkeypatch.setattr(settings, "auth_requests_per_minute", 60)
    monkeypatch.setattr(settings, "auth_checks_per_hour", 30)


def test_auth_secrets_must_be_configured_together():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_access_password="presentation-password-123")


def test_hosted_routes_require_login_and_accept_signed_token(hosted_auth):
    client = TestClient(app)
    assert client.get("/api/health").status_code == 200
    assert "access_control" in client.get("/api/health").json()
    assert client.get("/api/history").status_code == 401
    logged_in = client.post("/api/auth/login", json={"password": "presentation-password-123"})
    assert logged_in.status_code == 200
    token = logged_in.json()["access_token"]
    assert logged_in.json()["expires_in"] == settings.auth_token_ttl_seconds
    assert client.get("/api/auth/session", headers={"Authorization": f"Bearer {token}"}).json()["authenticated"]
    assert client.get("/api/history", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.get("/api/history", headers={"Authorization": f"Bearer {token}x"}).status_code == 401


def test_login_failures_are_rate_limited(hosted_auth, monkeypatch):
    monkeypatch.setattr(settings, "auth_login_attempts", 1)
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"password": "wrong-password"}).status_code == 401
    limited = client.post("/api/auth/login", json={"password": "presentation-password-123"})
    assert limited.status_code == 429
    assert int(limited.headers["retry-after"]) > 0


def test_authenticated_request_rate_limit(hosted_auth, monkeypatch):
    monkeypatch.setattr(settings, "auth_requests_per_minute", 1)
    client = TestClient(app)
    token = client.post("/api/auth/login", json={"password": "presentation-password-123"}).json()["access_token"]
    token_two = client.post("/api/auth/login", json={"password": "presentation-password-123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    headers_two = {"Authorization": f"Bearer {token_two}"}
    assert client.get("/api/auth/session", headers=headers).status_code == 200
    limited = client.get("/api/history", headers=headers_two)
    assert limited.status_code == 429
    assert "Retry-After" in limited.headers


def test_costly_check_hourly_limit(hosted_auth, monkeypatch):
    monkeypatch.setattr(settings, "auth_checks_per_hour", 1)

    async def fake_analyze(content, official_reference=None, mode="auto"):
        return {
            "id": "test", "created_at": "2026-12-21T00:00:00Z", "detected_mode": "message",
            "risk_level": "Low Risk", "risk_score": 0, "scam_type": "none", "headline": "Clear",
            "summary": "No warning signs.", "compare": None, "ml_judge": None, "red_flags": [],
            "safe_next_steps": [], "sources": [], "processing_ms": 1, "warnings": [],
        }

    monkeypatch.setattr("app.main.analyze_scam", fake_analyze)
    client = TestClient(app)
    token = client.post("/api/auth/login", json={"password": "presentation-password-123"}).json()["access_token"]
    token_two = client.post("/api/auth/login", json={"password": "presentation-password-123"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    headers_two = {"Authorization": f"Bearer {token_two}"}
    body = {"content": "A neutral sample message.", "mode": "message"}
    assert client.post("/api/scam-check", json=body, headers=headers).status_code == 200
    limited = client.post("/api/scam-check", json=body, headers=headers_two)
    assert limited.status_code == 429
    assert "hour" in limited.json()["detail"]


def test_fixed_window_counter_blocks_then_expires(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "database_path", str(tmp_path / "limits.db"))
    moments = iter([120, 121, 180])
    monkeypatch.setattr("app.usage_limits.time.time", lambda: next(moments))
    assert consume("test", 1, 60) == (True, 0)
    allowed, retry = consume("test", 1, 60)
    assert allowed is False and retry == 59
    assert consume("test", 1, 60) == (True, 0)
