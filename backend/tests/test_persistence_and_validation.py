from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.db.database import configure_database
from app.dependencies import get_app_settings, get_rate_limiter
from app.main import create_app
from app.utils.rate_limit import InMemoryRateLimiter


def _make_app(tmp_dir: str):
    db_path = Path(tmp_dir) / "regression.db"
    vault_dir = Path(tmp_dir) / "vault"
    vault_dir.mkdir(parents=True, exist_ok=True)
    configure_database(f"sqlite:///{db_path}")
    settings = Settings(
        app_env="test",
        demo_mode=True,
        database_url=f"sqlite:///{db_path}",
        upload_storage_dir=str(vault_dir),
        cookie_secure=False,
    )
    limiter = InMemoryRateLimiter()
    app = create_app()
    app.dependency_overrides[get_app_settings] = lambda: settings
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    return app


def _register(client: TestClient, email: str, name: str = "Test User") -> dict:
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123",
            "confirm_password": "Password123",
            "country": "India",
            "privacy_acknowledged": True,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_persistent_claims_without_product_and_with_product_stay_distinct():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_app(tmp)
        with TestClient(app) as client:
            u = _register(client, "owner@example.com", "Owner")
            csrf = u["csrf_token"]

            # 1. Create claim directly from uploaded invoice snapshot (no product_id)
            c1 = client.post(
                "/api/v2/claims",
                headers={"X-CSRF-Token": csrf},
                json={
                    "product_id": None,
                    "product_snapshot": {"product_name": "Sony WH-1000XM5", "brand": "Sony"},
                    "issue_description": "Left earcup emits static crackle continuously.",
                },
            )
            assert c1.status_code == 201, c1.text
            c1_id = c1.json()["id"]

            # Immediately visible in My Claims
            listed = client.get("/api/v2/claims").json()
            assert [row["id"] for row in listed] == [c1_id]
            assert listed[0]["product_name"] == "Sony WH-1000XM5"

            # 2. Add an unrelated product separately
            p = client.post(
                "/api/products",
                headers={"X-CSRF-Token": csrf},
                json={"product_name": "Dell XPS 13", "brand": "Dell"},
            )
            assert p.status_code == 201
            p_id = p.json()["id"]

            # 3. Create second claim linked to the registered product
            c2 = client.post(
                "/api/v2/claims",
                headers={"X-CSRF-Token": csrf},
                json={
                    "product_id": p_id,
                    "issue_description": "Battery drains from 100 percent to 20 percent in 40 minutes.",
                },
            )
            assert c2.status_code == 201
            c2_id = c2.json()["id"]
            assert c2_id != c1_id

            # Both claims persist as separate records
            listed_after = client.get("/api/v2/claims").json()
            assert {r["id"] for r in listed_after} == {c1_id, c2_id}

            # Survives logout + login (fresh session)
            assert client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 200
            r_login = client.post("/api/auth/login", json={"email": "owner@example.com", "password": "Password123"})
            assert r_login.status_code == 200
            listed_relogin = client.get("/api/v2/claims").json()
            assert {r["id"] for r in listed_relogin} == {c1_id, c2_id}


def test_account_isolation_blocks_cross_user_claims_and_products():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_app(tmp)
        with TestClient(app) as client_a, TestClient(app) as client_b:
            ua = _register(client_a, "alice@example.com", "Alice")
            csrf_a = ua["csrf_token"]
            prod_a = client_a.post(
                "/api/products",
                headers={"X-CSRF-Token": csrf_a},
                json={"product_name": "Alice Phone", "brand": "Samsung"},
            ).json()
            claim_a = client_a.post(
                "/api/v2/claims",
                headers={"X-CSRF-Token": csrf_a},
                json={
                    "product_id": prod_a["id"],
                    "issue_description": "Display flickers intermittently at low brightness.",
                },
            ).json()

            ub = _register(client_b, "bob@example.com", "Bob")
            csrf_b = ub["csrf_token"]

            # Bob cannot list, read, update, delete Alice's claim or attach Alice's product
            assert client_b.get("/api/v2/claims").json() == []
            assert client_b.get(f"/api/v2/claims/{claim_a['id']}").status_code == 404
            assert (
                client_b.patch(
                    f"/api/v2/claims/{claim_a['id']}",
                    headers={"X-CSRF-Token": csrf_b},
                    json={"issue_description": "Tampered"},
                ).status_code
                == 404
            )
            assert client_b.delete(f"/api/v2/claims/{claim_a['id']}", headers={"X-CSRF-Token": csrf_b}).status_code == 404
            assert (
                client_b.post(
                    "/api/v2/claims",
                    headers={"X-CSRF-Token": csrf_b},
                    json={"product_id": prod_a["id"], "issue_description": "Trying to steal product link."},
                ).status_code
                == 404
            )


def test_whitespace_and_max_length_validation_enforced():
    with tempfile.TemporaryDirectory() as tmp:
        app = _make_app(tmp)
        with TestClient(app) as client:
            u = _register(client, "val@example.com", "Validator")
            csrf = u["csrf_token"]

            # Demo claim whitespace-only issue rejected (422)
            up = client.post("/api/invoice/demo")
            cid = up.json()["claim_id"]
            ws = client.post(
                "/api/claim/agent/start",
                json={
                    "claim_id": cid,
                    "corrected_invoice": {"product_name": "Phone", "brand": "Samsung"},
                    "issue_description": "               ",
                },
            )
            assert ws.status_code == 422

            # Oversized issue description (>2000) rejected
            over = client.post(
                "/api/claim/agent/start",
                json={
                    "claim_id": cid,
                    "corrected_invoice": {"product_name": "Phone", "brand": "Samsung"},
                    "issue_description": "x" * 2001,
                },
            )
            assert over.status_code == 422

            # Oversized warranty_information (>1000) rejected
            over_w = client.post(
                "/api/claim/agent/start",
                json={
                    "claim_id": cid,
                    "corrected_invoice": {"product_name": "Phone", "brand": "Samsung", "warranty_information": "w" * 1001},
                    "issue_description": "Screen stops responding randomly.",
                },
            )
            assert over_w.status_code == 422

            # Oversized extended_warranty_info (>500) rejected
            over_ew = client.post(
                "/api/claim/agent/start",
                json={
                    "claim_id": cid,
                    "corrected_invoice": {"product_name": "Phone", "brand": "Samsung", "extended_warranty_info": "e" * 501},
                    "issue_description": "Screen stops responding randomly.",
                },
            )
            assert over_ew.status_code == 422

            # Product name whitespace-only rejected
            bad_prod = client.post(
                "/api/products",
                headers={"X-CSRF-Token": csrf},
                json={"product_name": "   ", "brand": "Dell"},
            )
            assert bad_prod.status_code == 422

            # Oversized product extended_warranty_details (>1000) rejected
            bad_ext = client.post(
                "/api/products",
                headers={"X-CSRF-Token": csrf},
                json={"product_name": "Dell Laptop", "extended_warranty_details": "z" * 1001},
            )
            assert bad_ext.status_code == 422

            # Oversized persistent claim issue_description (>2000) rejected
            bad_claim = client.post(
                "/api/v2/claims",
                headers={"X-CSRF-Token": csrf},
                json={"issue_description": "a" * 2001},
            )
            assert bad_claim.status_code == 422
