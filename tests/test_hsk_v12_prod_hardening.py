"""ADLC 2.2 Benchmark Suite — HSK Master WebApp v1.2 Production Security & Full-Stack Parity Tests."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from scripts.check_contract_parity import run_parity_check
from src.server import db, main
from src.server.hsk_core import utc_now_iso
from src.server.security import hash_session_token


@pytest.fixture
def isolated_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "hsk_v12_prod.db"
    monkeypatch.setenv("HSK_DB_PATH", str(db_file))
    db._initialized_paths.clear()
    main.rate_limiter.reset()
    db.init_db(db_file)
    with TestClient(main.app) as client:
        yield client
    main.rate_limiter.reset()


def test_prod_security_headers_include_hsts_and_permissions_policy(isolated_client: TestClient):
    resp = isolated_client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["version"] == "1.0.0"
    assert "max-age=31536000" in resp.headers.get("strict-transport-security", "")
    assert "geolocation=()" in resp.headers.get("permissions-policy", "")
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("x-content-type-options") == "nosniff"


def test_login_rate_limiting_returns_429_with_retry_after(
    isolated_client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setenv("HSK_RATE_LIMIT_LOGIN", "3")
    main.rate_limiter.reset()

    for _ in range(3):
        r = isolated_client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "wrongpassword"})
        assert r.status_code == 401

    blocked = isolated_client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "wrongpassword"}
    )
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"
    assert int(blocked.headers.get("retry-after", "0")) >= 1


def test_register_and_pii_reveal_rate_limiting(isolated_client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("HSK_RATE_LIMIT_REGISTER", "2")
    monkeypatch.setenv("HSK_RATE_LIMIT_REVEAL", "2")
    main.rate_limiter.reset()

    r1 = isolated_client.post(
        "/api/auth/register",
        json={
            "email": "u1@example.com",
            "password": "Password123!",
            "display_name": "User One",
            "phone": "0912345678",
        },
    )
    assert r1.status_code == 201
    token = r1.json()["token"]

    r2 = isolated_client.post(
        "/api/auth/register",
        json={"email": "u2@example.com", "password": "Password123!", "display_name": "User Two"},
    )
    assert r2.status_code == 201

    r3 = isolated_client.post(
        "/api/auth/register",
        json={"email": "u3@example.com", "password": "Password123!", "display_name": "User Three"},
    )
    assert r3.status_code == 429
    assert r3.json()["code"] == "RATE_LIMITED"

    # PII reveal rate limit (2 allowed, 3rd returns 429)
    hdr = {"Authorization": f"Bearer {token}"}
    for _ in range(2):
        rv = isolated_client.post("/api/privacy/reveal-phone", headers=hdr, json={"reason": "Verify exam contact"})
        assert rv.status_code == 200

    rv_blocked = isolated_client.post("/api/privacy/reveal-phone", headers=hdr, json={"reason": "Spam reveal"})
    assert rv_blocked.status_code == 429
    assert rv_blocked.json()["code"] == "RATE_LIMITED"


def test_session_24h_ttl_expiry_and_logout_all_devices(isolated_client: TestClient):
    r_reg = isolated_client.post(
        "/api/auth/register",
        json={"email": "ttl@example.com", "password": "Password123!", "display_name": "TTL Tester"},
    )
    assert r_reg.status_code == 201
    token1 = r_reg.json()["token"]

    r_login2 = isolated_client.post("/api/auth/login", json={"email": "ttl@example.com", "password": "Password123!"})
    assert r_login2.status_code == 200
    token2 = r_login2.json()["token"]

    # Both devices active
    assert isolated_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token1}"}).status_code == 200
    assert isolated_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token2}"}).status_code == 200

    # Logout all devices revokes BOTH tokens immediately
    r_out = isolated_client.post("/api/auth/logout-all", headers={"Authorization": f"Bearer {token1}"})
    assert r_out.status_code == 200
    assert r_out.json()["revoked"] is True
    assert r_out.json()["revoked_sessions"] == 2

    assert isolated_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token1}"}).status_code == 401
    assert isolated_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token2}"}).status_code == 401

    # Fresh session backdated past 24h TTL returns 401 SESSION_EXPIRED
    r_login3 = isolated_client.post("/api/auth/login", json={"email": "ttl@example.com", "password": "Password123!"})
    token3 = r_login3.json()["token"]
    expired_iso = utc_now_iso(datetime.now(UTC) - timedelta(hours=1))
    with db.get_conn() as conn:
        conn.execute(
            "UPDATE sessions SET expires_at = ? WHERE token_hash = ?",
            (expired_iso, hash_session_token(token3)),
        )
    r_exp = isolated_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token3}"})
    assert r_exp.status_code == 401
    assert r_exp.json()["code"] == "SESSION_EXPIRED"


def test_adlc_22_zero_token_contract_to_ui_parity_and_zero_xss():
    result = run_parity_check()
    assert result["passed"] is True, f"Contract/UI parity drift detected: {result}"
    assert result["backend_routes_count"] >= 24
    assert result["documented_routes_count"] == result["backend_routes_count"]
    assert result["missing_in_openapi"] == []
    assert result["missing_in_frontend"] == []
    assert result["orphan_frontend_calls"] == []
    assert result["dom_xss_sinks_count"] == 0
    assert result["llm_tokens_used"] == 0
