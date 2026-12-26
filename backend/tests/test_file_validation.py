import pytest

from app.exceptions import AppError
from app.utils.file_validation import validate_and_inspect_upload
from tests.conftest import make_image_bytes, make_minimal_pdf


def test_valid_pdf_upload():
    pdf = make_minimal_pdf("Invoice #123 Samsung Galaxy S24 INR 74999 Purchase Date 2026-06-15 Seller Demo Store")
    result = validate_and_inspect_upload("invoice.pdf", "application/pdf", pdf, 10 * 1024 * 1024)
    assert result.kind == "pdf"
    assert result.mime_type == "application/pdf"
    assert "Samsung Galaxy S24" in (result.pdf_text or "")


def test_valid_jpg_and_png_uploads():
    jpg = make_image_bytes("JPEG")
    r_jpg = validate_and_inspect_upload("bill.jpg", "image/jpeg", jpg, 10 * 1024 * 1024)
    assert r_jpg.kind == "image"
    assert r_jpg.mime_type == "image/jpeg"

    png = make_image_bytes("PNG")
    r_png = validate_and_inspect_upload("bill.png", "image/png", png, 10 * 1024 * 1024)
    assert r_png.kind == "image"
    assert r_png.mime_type == "image/png"


def test_unsupported_file_format():
    with pytest.raises(AppError) as exc:
        validate_and_inspect_upload("notes.txt", "text/plain", b"hello world", 10 * 1024 * 1024)
    assert exc.value.status_code == 415


def test_extension_content_mismatch_rejected():
    png = make_image_bytes("PNG")
    with pytest.raises(AppError) as exc:
        validate_and_inspect_upload("fake.pdf", "application/pdf", png, 10 * 1024 * 1024)
    assert exc.value.status_code == 415


def test_oversized_file_rejected():
    huge = b"%PDF-1.4" + b"0" * 200
    with pytest.raises(AppError) as exc:
        validate_and_inspect_upload("big.pdf", "application/pdf", huge, 100)
    assert exc.value.status_code == 413


def test_corrupted_pdf_rejected():
    with pytest.raises(AppError) as exc:
        validate_and_inspect_upload("bad.pdf", "application/pdf", b"%PDF-1.4 corrupted garbage bytes", 10 * 1024 * 1024)
    assert exc.value.status_code == 400
    assert exc.value.code == "CORRUPTED_PDF"


def test_encrypted_pdf_rejected():
    enc = make_minimal_pdf("secret", encrypted=True)
    with pytest.raises(AppError) as exc:
        validate_and_inspect_upload("locked.pdf", "application/pdf", enc, 10 * 1024 * 1024)
    assert exc.value.status_code == 400
    assert exc.value.code == "ENCRYPTED_PDF"


def test_corrupted_image_rejected():
    bad_png = b"\x89PNG\r\n\x1a\nnot-a-real-png"
    with pytest.raises(AppError) as exc:
        validate_and_inspect_upload("bad.png", "image/png", bad_png, 10 * 1024 * 1024)
    assert exc.value.status_code == 400
    assert exc.value.code == "CORRUPTED_IMAGE"
