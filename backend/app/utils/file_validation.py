from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.exceptions import AppError

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
}

MAX_IMAGE_PIXELS = 40_000_000  # 40 MP hard cap against decompression bombs
MAX_IMAGE_DIMENSION = 10_000
MIN_USABLE_PDF_TEXT_CHARS = 80
MAX_PDF_PAGES_TEXT_EXTRACT = 12

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

Kind = Literal["pdf", "image"]


@dataclass
class ValidatedInvoiceFile:
    filename: str
    mime_type: str
    kind: Kind
    raw_bytes: bytes
    output_extension: str = ".pdf"
    pdf_text: Optional[str] = None
    pdf_page_count: Optional[int] = None
    image_width: Optional[int] = None
    image_height: Optional[int] = None


def sanitize_filename(filename: Optional[str]) -> str:
    raw = (filename or "invoice").strip()
    raw = Path(raw).name  # strip directory components
    cleaned = re.sub(r"[^A-Za-z0-9._ -]", "_", raw)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if not cleaned:
        cleaned = "invoice"
    return cleaned[:120]


def detect_mime_from_magic(data: bytes) -> Optional[str]:
    if len(data) < 8:
        return None
    if data.startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    return None


def validate_and_inspect_upload(
    filename: Optional[str],
    declared_content_type: Optional[str],
    data: bytes,
    max_upload_bytes: int,
) -> ValidatedInvoiceFile:
    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower()

    if not data:
        raise AppError(400, "EMPTY_FILE", "The uploaded file is empty. Please choose a valid invoice.")

    if len(data) > max_upload_bytes:
        max_mb = max_upload_bytes // (1024 * 1024)
        raise AppError(
            413,
            "FILE_TOO_LARGE",
            f"The file exceeds the maximum allowed size of {max_mb} MB.",
        )

    detected_mime = detect_mime_from_magic(data)
    if detected_mime is None or detected_mime not in ALLOWED_MIME_TYPES:
        raise AppError(
            415,
            "UNSUPPORTED_FILE_FORMAT",
            "Unsupported file format. Please upload a valid PDF, JPG, JPEG, or PNG invoice.",
        )

    if ext and ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            415,
            "UNSUPPORTED_FILE_FORMAT",
            "Unsupported file extension. Please upload a PDF, JPG, JPEG, or PNG file.",
        )

    # Reject misleading mismatches (e.g. a PNG renamed to .pdf)
    ext_to_mime = {
        ".pdf": "application/pdf",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
    }
    if ext in ext_to_mime and ext_to_mime[ext] != detected_mime:
        raise AppError(
            415,
            "FILE_CONTENT_MISMATCH",
            "The file content does not match its extension. Please upload an unmodified PDF, JPG, or PNG invoice.",
        )

    if declared_content_type:
        norm_ct = declared_content_type.split(";")[0].strip().lower()
        # Allow application/octet-stream from generic clients if magic bytes are valid
        if norm_ct and norm_ct not in ALLOWED_MIME_TYPES and norm_ct != "application/octet-stream":
            raise AppError(
                415,
                "UNSUPPORTED_FILE_FORMAT",
                "Unsupported content type. Please upload a valid PDF, JPG, JPEG, or PNG invoice.",
            )

    if detected_mime == "application/pdf":
        pdf_text, page_count = _inspect_pdf(data)
        return ValidatedInvoiceFile(
            filename=safe_name,
            mime_type=detected_mime,
            kind="pdf",
            raw_bytes=data,
            output_extension=".pdf",
            pdf_text=pdf_text,
            pdf_page_count=page_count,
        )

    processed_bytes, final_mime, width, height = _inspect_image(data, detected_mime)
    out_ext = ".png" if final_mime == "image/png" else ".jpg"
    return ValidatedInvoiceFile(
        filename=safe_name,
        mime_type=final_mime,
        kind="image",
        raw_bytes=processed_bytes,
        output_extension=out_ext,
        image_width=width,
        image_height=height,
    )


def _inspect_pdf(data: bytes) -> tuple[str, int]:
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise AppError(
                400,
                "ENCRYPTED_PDF",
                "This PDF is password-protected or encrypted. Please upload an unlocked copy.",
            )
        page_count = len(reader.pages)
        if page_count == 0:
            raise AppError(
                400,
                "CORRUPTED_PDF",
                "This PDF contains no readable pages. Please upload a valid invoice.",
            )
        chunks: list[str] = []
        for page in reader.pages[:MAX_PDF_PAGES_TEXT_EXTRACT]:
            extracted = page.extract_text() or ""
            if extracted.strip():
                chunks.append(extracted.strip())
        combined = "\n\n".join(chunks).strip()
        return combined, page_count
    except AppError:
        raise
    except (PdfReadError, ValueError, KeyError, OSError, EOFError):
        raise AppError(
            400,
            "CORRUPTED_PDF",
            "The uploaded PDF appears corrupted or malformed. Please try another file.",
        )


def _inspect_image(data: bytes, detected_mime: str) -> tuple[bytes, str, int, int]:
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            if width <= 0 or height <= 0:
                raise AppError(400, "CORRUPTED_IMAGE", "The uploaded image has invalid dimensions.")
            if width > MAX_IMAGE_DIMENSION or height > MAX_IMAGE_DIMENSION:
                raise AppError(
                    400,
                    "IMAGE_DIMENSIONS_TOO_LARGE",
                    f"Image dimensions ({width}x{height}) exceed the maximum allowed limit of {MAX_IMAGE_DIMENSION}px.",
                )
            if width * height > MAX_IMAGE_PIXELS:
                raise AppError(
                    400,
                    "IMAGE_TOO_LARGE_PIXELS",
                    "The uploaded image resolution is too large to process safely.",
                )
            # Re-encode to strip unsafe metadata and ensure consistent orientation for OCR/vision
            img = ImageOps.exif_transpose(img)
            output = io.BytesIO()
            if detected_mime == "image/png":
                img.save(output, format="PNG", optimize=True)
                return output.getvalue(), "image/png", width, height
            if img.mode not in ("RGB", "L"):
                img = img.convert("RGB")
            img.save(output, format="JPEG", quality=92)
            return output.getvalue(), "image/jpeg", width, height
    except AppError:
        raise
    except Image.DecompressionBombError:
        raise AppError(
            400,
            "IMAGE_TOO_LARGE_PIXELS",
            "The uploaded image could not be decoded safely due to excessive pixel dimensions.",
        )
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise AppError(
            400,
            "CORRUPTED_IMAGE",
            "The uploaded image appears corrupted or unreadable. Please try another file.",
        )
