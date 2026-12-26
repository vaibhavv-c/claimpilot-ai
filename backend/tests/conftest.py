from __future__ import annotations

import io
from datetime import date

import pytest
from PIL import Image
from pypdf import PdfWriter


def make_minimal_pdf(text_stream: str = "", encrypted: bool = False) -> bytes:
    """Create a valid PDF byte payload in memory."""
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    if text_stream:
        # Inject a minimal valid PDF content stream using built-in Helvetica font
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        font_dict = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font_dict)
        resources = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        page[NameObject("/Resources")] = resources

        safe = text_stream.replace("(", "\\(").replace(")", "\\)")
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1", "replace"))
        stream_ref = writer._add_object(stream)
        page[NameObject("/Contents")] = stream_ref

    if encrypted:
        writer.encrypt("secret123")

    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (120, 80)) -> bytes:
    img = Image.new("RGB", size, color=(240, 245, 235))
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


@pytest.fixture
def today_fixed() -> date:
    return date(2026, 12, 25)
