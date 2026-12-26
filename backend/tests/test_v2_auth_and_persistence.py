from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db.database import configure_database
from app.dependencies import get_app_settings
from app.main import create_app
from app.utils.rate_limit import InMemoryRateLimiter
from app.dependencies import get_rate_limiter
from tests.conftest import make_minimal_pdf


@pytest.fixture
def v2_client():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_cp_v2.db"
        vault_dir = Path(tmpdir) / "vault"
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

        with TestClient(app) as client:
            yield client


def _register(client: TestClient, name: str, email: str, password: str = "SafePass123"):
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "country": "India",
            "privacy_acknowledged": True,
        },
    )
    return r


def test_auth_csrf_and_user_isolation(v2_client: TestClient):
    # Unauthenticated blocked
    assert v2_client.get("/api/dashboard/summary").status_code == 401
    assert v2_client.get("/api/products").status_code == 401

    # Register User A
    reg_a = _register(v2_client, "Alice Sharma", "alice@example.com")
    assert reg_a.status_code == 201
    csrf_a = reg_a.json()["csrf_token"]
    assert csrf_a

    # Duplicate email rejected
    dup = _register(v2_client, "Alice Clone", "alice@example.com")
    assert dup.status_code == 409

    # CSRF enforced on state-changing cookie requests
    no_csrf = v2_client.post("/api/products", json={"product_name": "No CSRF Phone"})
    assert no_csrf.status_code == 403

    # Create product as User A
    prod_r = v2_client.post(
        "/api/products",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "product_name": "Samsung Galaxy S24",
            "brand": "Samsung",
            "model_number": "SM-S921B",
            "category": "Smartphone",
            "purchase_date": "2026-07-01",
            "purchase_price": 74999,
            "currency": "INR",
            "invoice_number": "INV-ALICE-01",
            "warranty_duration_months": 12,
        },
    )
    assert prod_r.status_code == 201
    prod_id = prod_r.json()["id"]
    assert prod_r.json()["warranty_status"] == "Active"

    # Duplicate detection
    dup_prod = v2_client.post(
        "/api/products",
        headers={"X-CSRF-Token": csrf_a},
        json={"product_name": "Samsung Galaxy S24", "invoice_number": "INV-ALICE-01"},
    )
    assert dup_prod.status_code == 409

    # Upload document to vault
    pdf = make_minimal_pdf("Alice Samsung Invoice INV-ALICE-01")
    doc_r = v2_client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf_a},
        files={"file": ("alice_inv.pdf", pdf, "application/pdf")},
        data={"product_id": prod_id, "document_type": "purchase_invoice"},
    )
    assert doc_r.status_code == 201
    doc_id = doc_r.json()["id"]

    # Download document works for owner
    dl = v2_client.get(f"/api/documents/{doc_id}/download")
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF-")

    # Create claim reusing product (Case I)
    cl_r = v2_client.post(
        "/api/v2/claims",
        headers={"X-CSRF-Token": csrf_a},
        json={
            "product_id": prod_id,
            "issue_description": "Battery drains rapidly during normal daily use.",
            "reported_damage": "no",
            "liquid_damage": "no",
        },
    )
    assert cl_r.status_code == 201
    claim_id = cl_r.json()["id"]
    # Existing invoice automatically attached!
    assert any(d["id"] == doc_id for d in cl_r.json()["attached_documents"])

    # Update claim status & action plan
    upd_r = v2_client.patch(
        f"/api/v2/claims/{claim_id}",
        headers={"X-CSRF-Token": csrf_a},
        json={"claim_status": "submitted_by_user", "action_plan_state": {"0": True}},
    )
    assert upd_r.status_code == 200
    assert upd_r.json()["claim_status"] == "submitted_by_user"
    assert upd_r.json()["action_plan_state"]["0"] is True

    # Dashboard reflects dynamic data
    dash = v2_client.get("/api/dashboard/summary").json()
    assert dash["counts"]["total_products"] == 1
    assert dash["counts"]["open_claims"] == 1
    assert dash["counts"]["total_documents"] == 1

    # Logout revokes session
    lo = v2_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_a})
    assert lo.status_code == 200
    assert v2_client.get("/api/auth/me").status_code == 401

    # Register User B — must NOT see User A's product, doc, or claim
    reg_b = _register(v2_client, "Bob Verma", "bob@example.com")
    assert reg_b.status_code == 201
    csrf_b = reg_b.json()["csrf_token"]
    assert v2_client.get("/api/products").json() == []
    assert v2_client.get(f"/api/products/{prod_id}").status_code == 404
    assert v2_client.get(f"/api/documents/{doc_id}/download").status_code == 404
    assert v2_client.get(f"/api/v2/claims/{claim_id}").status_code == 404
    assert v2_client.delete(f"/api/products/{prod_id}", headers={"X-CSRF-Token": csrf_b}).status_code == 404

    # Incorrect password rejected
    v2_client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_b})
    bad_pw = v2_client.post("/api/auth/login", json={"email": "alice@example.com", "password": "WrongPassword1"})
    assert bad_pw.status_code == 401

    # Valid login persists across logout/login
    ok_login = v2_client.post("/api/auth/login", json={"email": "alice@example.com", "password": "SafePass123", "remember_me": True})
    assert ok_login.status_code == 200
    assert len(v2_client.get("/api/products").json()) == 1
