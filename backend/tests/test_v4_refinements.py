from __future__ import annotations

import io
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import event

from app.config import Settings
from app.db.database import configure_database, get_engine
from app.db.migrations import run_safe_migrations
from app.dependencies import get_app_settings, get_rate_limiter
from app.main import create_app
from app.storage.policy_cache import PolicyResearchCache
from app.utils.rate_limit import InMemoryRateLimiter


def _make_jpeg_with_exif_and_trailing_comment() -> tuple[bytes, int]:
    """Create a JPEG whose original bytes differ materially from re-encoded validated bytes."""
    img = Image.new("RGB", (64, 48), color=(30, 120, 90))
    exif = Image.Exif()
    exif[0x0112] = 6  # Orientation = Rotate 90 CW (triggers EXIF transpose!)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=98, exif=exif.tobytes())
    raw = buf.getvalue()
    # Add trailing bytes that Pillow re-encode strips
    return raw + b"EXIF_MARKER_NOISE" * 20, len(raw)


@pytest.fixture
def v4_env():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test_v4.db"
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
            reg = client.post(
                "/api/auth/register",
                json={
                    "full_name": "Test User",
                    "email": "v4@example.com",
                    "password": "Password123",
                    "confirm_password": "Password123",
                    "country": "India",
                    "privacy_acknowledged": True,
                },
            )
            assert reg.status_code == 201
            csrf = reg.json()["csrf_token"]
            yield client, csrf, vault_dir, db_path


def test_validated_image_bytes_are_persisted_not_raw(v4_env):
    client, csrf, vault_dir, _ = v4_env
    original_bytes, _ = _make_jpeg_with_exif_and_trailing_comment()

    res = client.post(
        "/api/documents/upload",
        headers={"X-CSRF-Token": csrf},
        files={"file": ("photo.jpeg", original_bytes, "image/jpeg")},
        data={"document_type": "defect_photograph"},
    )
    assert res.status_code == 201
    doc = res.json()
    stored_files = list(vault_dir.iterdir())
    assert len(stored_files) == 1
    stored_bytes = stored_files[0].read_bytes()

    # Processed bytes MUST differ from raw bytes (EXIF + trailing bytes stripped)
    assert stored_bytes != original_bytes
    assert b"EXIF_MARKER_NOISE" not in stored_bytes
    assert doc["file_size"] == len(stored_bytes)
    assert doc["mime_type"] == "image/jpeg"
    assert stored_files[0].suffix == ".jpg"

    # Verify rotated dimensions (64x48 rotated 90 CW -> 48x64)
    with Image.open(io.BytesIO(stored_bytes)) as saved_img:
        assert saved_img.size == (48, 64)


def test_upload_db_failure_cleans_up_orphaned_file(v4_env):
    client, csrf, vault_dir, _ = v4_env
    raw_bytes, _ = _make_jpeg_with_exif_and_trailing_comment()

    with patch("sqlalchemy.orm.Session.commit", side_effect=RuntimeError("simulated DB failure")):
        with pytest.raises(RuntimeError):
            client.post(
                "/api/documents/upload",
                headers={"X-CSRF-Token": csrf},
                files={"file": ("fail.jpg", raw_bytes, "image/jpeg")},
                data={"document_type": "other"},
            )
    # Compensating cleanup must leave zero orphaned files in vault
    assert list(vault_dir.iterdir()) == []


def test_error_envelope_includes_retryable_and_request_id(v4_env):
    client, _, _, _ = v4_env
    res = client.get("/api/products/nonexistent-id")
    assert res.status_code == 404
    err = res.json()["error"]
    assert err["code"] == "PRODUCT_NOT_FOUND"
    assert err["retryable"] is False
    assert err["request_id"]
    assert res.headers.get("X-Request-ID") == err["request_id"]

    res2 = client.get("/api/does-not-exist")
    assert res2.status_code == 404
    err2 = res2.json()["error"]
    assert err2["code"] == "NOT_FOUND"
    assert "retryable" in err2
    assert err2["request_id"]
    assert res2.headers.get("X-Request-ID") == err2["request_id"]


def test_pagination_and_no_n_plus_one_on_products(v4_env):
    client, csrf, _, _ = v4_env
    for i in range(12):
        r = client.post(
            "/api/products",
            headers={"X-CSRF-Token": csrf},
            json={
                "product_name": f"Device Model {i:02d}",
                "brand": "Samsung",
                "category": "Smartphone",
                "purchase_date": "2026-06-01",
                "warranty_duration_months": 12,
                "confirm_duplicate": True,
            },
        )
        assert r.status_code == 201

    # Paginated request
    p1 = client.get("/api/products?page=1&page_size=5")
    assert p1.status_code == 200
    body1 = p1.json()
    assert body1["page"] == 1
    assert body1["page_size"] == 5
    assert body1["total_items"] == 12
    assert body1["total_pages"] == 3
    assert len(body1["items"]) == 5

    p3 = client.get("/api/products?page=3&page_size=5")
    assert len(p3.json()["items"]) == 2

    # Measure SQL query count for listing 12 products (should be <= 6 constant queries, NOT 24+)
    engine = get_engine()
    sql_count = 0

    def _count_sql(*_args, **_kwargs):
        nonlocal sql_count
        sql_count += 1

    event.listen(engine, "before_cursor_execute", _count_sql)
    try:
        res_all = client.get("/api/products")
        assert res_all.status_code == 200
        assert len(res_all.json()) == 12
    finally:
        event.remove(engine, "before_cursor_execute", _count_sql)

    assert sql_count <= 6, f"Expected constant queries without N+1, got {sql_count}"


def test_policy_cache_singleflight_deduplicates_concurrent_requests():
    cache = PolicyResearchCache(ttl_minutes=60)
    calls = 0
    lock = threading.Lock()

    def _slow_fetch():
        nonlocal calls
        with lock:
            calls += 1
        time.sleep(0.08)
        return "2026-12-25", [{"title": "Samsung IN", "url": "https://www.samsung.com/in/", "content": "12 months", "score": 0.9}]

    results = []

    def _runner():
        results.append(cache.get_or_fetch("Samsung S24 IN warranty", ["samsung.com"], "advanced", _slow_fetch))

    threads = [threading.Thread(target=_runner) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert calls == 1, f"Expected singleflight to make 1 call, made {calls}"
    assert sum(1 for from_cache, _, _ in results if from_cache) == 3
    assert cache.stats()["entries"] == 1
    assert cache.invalidate("Samsung S24 IN warranty", ["samsung.com"], "advanced") is True
    assert cache.stats()["entries"] == 0


def test_alembic_fresh_migration_on_disposable_sqlite():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_file = Path(tmpdir) / "fresh_alembic.db"
        url = f"sqlite:///{db_file}"
        status = run_safe_migrations(database_url=url, create_backup=False)
        assert status == "upgraded"
        assert db_file.exists()


def test_timezone_india_available():
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Asia/Kolkata")
    assert tz.key == "Asia/Kolkata"
