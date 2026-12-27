from __future__ import annotations

import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from google.auth.exceptions import GoogleAuthError

from app.config import Settings
from app.db.database import configure_database
from app.db.migrations import run_safe_migrations
from app.dependencies import get_app_settings, get_rate_limiter
from app.main import create_app
from app.services.google_auth_service import clear_replay_cache
from app.utils.rate_limit import InMemoryRateLimiter


@pytest.fixture(autouse=True)
def _reset_google_replay_cache():
    clear_replay_cache()
    yield
    clear_replay_cache()


def _make_app(tmp_dir: str, google_client_id: str = "123456-test.apps.googleusercontent.com"):
    db_path = Path(tmp_dir) / "test_google_auth.db"
    vault_dir = Path(tmp_dir) / "vault"
    vault_dir.mkdir(parents=True, exist_ok=True)
    configure_database(f"sqlite:///{db_path}")
    settings = Settings(
        app_env="test",
        demo_mode=True,
        google_client_id=google_client_id,
        database_url=f"sqlite:///{db_path}",
        upload_storage_dir=str(vault_dir),
        cookie_secure=False,
    )
    limiter = InMemoryRateLimiter()
    app = create_app()
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    return app, db_path


def _fake_claims(
    *,
    sub: str = "google-sub-1001",
    email: str = "googleuser@example.com",
    email_verified: bool = True,
    iss: str = "https://accounts.google.com",
    name: str = "Google Test User",
    picture: str = "https://lh3.googleusercontent.com/a/test",
    iat: float | None = None,
    exp: float | None = None,
    jti: str | None = None,
):
    now = time.time()
    claims = {
        "sub": sub,
        "email": email,
        "email_verified": email_verified,
        "iss": iss,
        "name": name,
        "picture": picture,
        "iat": now if iat is None else iat,
        "exp": now + 3600 if exp is None else exp,
    }
    if jti is not None:
        claims["jti"] = jti
    return claims


def test_google_auth_unconfigured_fails_gracefully():
    with tempfile.TemporaryDirectory() as tmp:
        app, _ = _make_app(tmp, google_client_id="")
        with TestClient(app) as client:
            st = client.get("/api/auth/google/status")
            assert st.status_code == 200
            assert st.json() == {"configured": False}

            res = client.post("/api/auth/google", json={"credential": "x" * 40})
            assert res.status_code == 503
            assert res.json()["error"]["code"] == "GOOGLE_AUTH_NOT_CONFIGURED"


def test_google_signup_returning_login_and_password_blocked():
    with tempfile.TemporaryDirectory() as tmp:
        app, _ = _make_app(tmp)
        with TestClient(app) as client:
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(sub="sub-alpha", email="alpha@example.com", name="Alpha User"),
            ):
                # 1. New Google user signup
                r1 = client.post("/api/auth/google", json={"credential": "tok-" + "a" * 30})
                assert r1.status_code == 200
                u1 = r1.json()
                assert u1["auth_provider"] == "google"
                assert u1["google_linked"] is True
                assert u1["email_verified"] is True
                csrf = u1["csrf_token"]

                # Create a product to verify persistence across logins
                prod = client.post(
                    "/api/products",
                    headers={"X-CSRF-Token": csrf},
                    json={"product_name": "Pixel 9", "brand": "Google"},
                )
                assert prod.status_code == 201

                # Logout
                assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200

                # Google-only user cannot sign in with password
                pw_try = client.post(
                    "/api/auth/login",
                    json={"email": "alpha@example.com", "password": "anypassword123"},
                )
                assert pw_try.status_code == 401

                # 2. Returning Google user accesses the EXACT same account & products
                r2 = client.post("/api/auth/google", json={"credential": "tok-" + "b" * 30})
                assert r2.status_code == 200
                assert r2.json()["id"] == u1["id"]
                prods = client.get("/api/products").json()
                assert len(prods) == 1 and prods[0]["product_name"] == "Pixel 9"


def test_no_silent_merge_and_secure_account_linking():
    with tempfile.TemporaryDirectory() as tmp:
        app, _ = _make_app(tmp)
        with TestClient(app) as client:
            # Register local email/password user first
            reg = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Local User",
                    "email": "local@example.com",
                    "password": "Password123",
                    "confirm_password": "Password123",
                    "country": "India",
                    "privacy_acknowledged": True,
                },
            )
            assert reg.status_code == 201
            local_id = reg.json()["id"]
            csrf = reg.json()["csrf_token"]

            # Attempt unauthenticated Google sign-in with SAME email -> MUST NOT silently merge!
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(sub="sub-local-link", email="local@example.com"),
            ):
                conflict = client.post("/api/auth/google", json={"credential": "tok-" + "c" * 30})
                assert conflict.status_code == 409
                assert conflict.json()["error"]["code"] == "GOOGLE_EMAIL_CONFLICT"

                # Linking without current_password -> 422 validation error
                missing_pw = client.post(
                    "/api/auth/google/link",
                    headers={"X-CSRF-Token": csrf},
                    json={"credential": "tok-" + "m" * 30},
                )
                assert missing_pw.status_code == 422

                # Linking with wrong current_password -> 401 INVALID_CREDENTIALS
                wrong_pw = client.post(
                    "/api/auth/google/link",
                    headers={"X-CSRF-Token": csrf},
                    json={"credential": "tok-" + "n" * 30, "current_password": "WrongPassword999"},
                )
                assert wrong_pw.status_code == 401
                assert wrong_pw.json()["error"]["code"] == "INVALID_CREDENTIALS"

                # Authenticated user explicitly links Google with CSRF token + current password
                linked = client.post(
                    "/api/auth/google/link",
                    headers={"X-CSRF-Token": csrf},
                    json={"credential": "tok-" + "d" * 30, "current_password": "Password123"},
                )
                assert linked.status_code == 200
                assert linked.json()["id"] == local_id
                assert linked.json()["auth_provider"] == "both"
                assert linked.json()["google_linked"] is True

                # Now Google sign-in succeeds and returns the exact same account!
                assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
                g_login = client.post("/api/auth/google", json={"credential": "tok-" + "e" * 30})
                assert g_login.status_code == 200
                assert g_login.json()["id"] == local_id

            # Second user cannot link the SAME Google sub
            reg2 = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Other User",
                    "email": "other@example.com",
                    "password": "Password123",
                    "confirm_password": "Password123",
                    "country": "India",
                    "privacy_acknowledged": True,
                },
            )
            assert reg2.status_code == 201
            csrf2 = reg2.json()["csrf_token"]
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(sub="sub-local-link", email="other@example.com"),
            ):
                dup_link = client.post(
                    "/api/auth/google/link",
                    headers={"X-CSRF-Token": csrf2},
                    json={"credential": "tok-" + "f" * 30, "current_password": "Password123"},
                )
                assert dup_link.status_code == 409
                assert dup_link.json()["error"]["code"] == "GOOGLE_ALREADY_LINKED"


def test_google_token_validation_errors():
    with tempfile.TemporaryDirectory() as tmp:
        app, _ = _make_app(tmp)
        with TestClient(app) as client:
            # Invalid/expired token
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                side_effect=ValueError("Token expired"),
            ):
                res = client.post("/api/auth/google", json={"credential": "tok-" + "x" * 30})
                assert res.status_code == 401
                assert res.json()["error"]["code"] == "INVALID_GOOGLE_TOKEN"

            # Wrong issuer
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(iss="https://evil.example.com"),
            ):
                res = client.post("/api/auth/google", json={"credential": "tok-" + "y" * 30})
                assert res.status_code == 401
                assert res.json()["error"]["code"] == "INVALID_GOOGLE_TOKEN"

            # Unverified email
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(email_verified=False),
            ):
                res = client.post("/api/auth/google", json={"credential": "tok-" + "z" * 30})
                assert res.status_code == 403
                assert res.json()["error"]["code"] == "GOOGLE_EMAIL_UNVERIFIED"

            # Transport/service failure
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                side_effect=GoogleAuthError("Network down"),
            ):
                res = client.post("/api/auth/google", json={"credential": "tok-" + "w" * 30})
                assert res.status_code == 503
                assert res.json()["error"]["code"] == "GOOGLE_AUTH_UNAVAILABLE"

            # Future issued-at (iat) rejected
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(iat=time.time() + 600),
            ):
                res = client.post("/api/auth/google", json={"credential": "tok-" + "f" * 30})
                assert res.status_code == 401
                assert res.json()["error"]["code"] == "INVALID_GOOGLE_TOKEN"


def test_google_token_replay_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        app, _ = _make_app(tmp)
        with TestClient(app) as client:
            replayed_token = "tok-replay-" + "r" * 30
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(sub="sub-replay", email="replay@example.com", jti="jti-unique-1"),
            ):
                first = client.post("/api/auth/google", json={"credential": replayed_token})
                assert first.status_code == 200

                second = client.post("/api/auth/google", json={"credential": replayed_token})
                assert second.status_code == 401
                assert second.json()["error"]["code"] == "REPLAYED_GOOGLE_TOKEN"


def test_alembic_migration_0002_runs_cleanly():
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "migrate_gauth.db"
        url = f"sqlite:///{db_path}"
        result = run_safe_migrations(database_url=url, create_backup=False)
        assert result == "upgraded"
        # Idempotent second run
        assert run_safe_migrations(database_url=url, create_backup=False) == "upgraded"


def test_safe_google_unlinking_and_last_method_protection():
    with tempfile.TemporaryDirectory() as tmp:
        app, _ = _make_app(tmp)
        with TestClient(app) as client:
            # 1. Google-only user CANNOT unlink their only sign-in method
            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(sub="sub-only", email="gonly@example.com"),
            ):
                g_reg = client.post("/api/auth/google", json={"credential": "tok-" + "g" * 30})
                assert g_reg.status_code == 200
                g_csrf = g_reg.json()["csrf_token"]
                blocked = client.post(
                    "/api/auth/google/unlink",
                    headers={"X-CSRF-Token": g_csrf},
                    json={"current_password": "Password123"},
                )
                assert blocked.status_code == 409
                assert blocked.json()["error"]["code"] == "CANNOT_UNLINK_LAST_METHOD"
                assert client.post("/api/auth/logout", headers={"X-CSRF-Token": g_csrf}).status_code == 200

            # 2. Local user links Google, adds a product, then safely unlinks with password
            reg = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Dual User",
                    "email": "dual@example.com",
                    "password": "Password123",
                    "confirm_password": "Password123",
                    "country": "India",
                    "privacy_acknowledged": True,
                },
            )
            assert reg.status_code == 201
            csrf = reg.json()["csrf_token"]
            uid = reg.json()["id"]

            prod = client.post(
                "/api/products",
                headers={"X-CSRF-Token": csrf},
                json={"product_name": "LG OLED", "brand": "LG"},
            )
            assert prod.status_code == 201

            with patch(
                "app.services.google_auth_service.id_token.verify_oauth2_token",
                return_value=_fake_claims(sub="sub-dual", email="dual@example.com"),
            ):
                linked = client.post(
                    "/api/auth/google/link",
                    headers={"X-CSRF-Token": csrf},
                    json={"credential": "tok-" + "l" * 30, "current_password": "Password123"},
                )
                assert linked.status_code == 200
                assert linked.json()["auth_provider"] == "both"

            # Wrong password rejected
            bad_unlink = client.post(
                "/api/auth/google/unlink",
                headers={"X-CSRF-Token": csrf},
                json={"current_password": "WrongPassword1"},
            )
            assert bad_unlink.status_code == 401
            assert bad_unlink.json()["error"]["code"] == "INVALID_CREDENTIALS"

            # Correct password unlinks cleanly while preserving user ID and product
            unlinked = client.post(
                "/api/auth/google/unlink",
                headers={"X-CSRF-Token": csrf},
                json={"current_password": "Password123"},
            )
            assert unlinked.status_code == 200
            assert unlinked.json()["id"] == uid
            assert unlinked.json()["auth_provider"] == "local"
            assert unlinked.json()["google_linked"] is False
            assert len(client.get("/api/products").json()) == 1
