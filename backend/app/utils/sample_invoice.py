from __future__ import annotations

import io
from datetime import timedelta

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.utils.date_calculator import get_today_india


def generate_synthetic_samsung_invoice_pdf() -> bytes:
    """
    Generate a clean, visibly labelled synthetic tax invoice PDF in memory.
    Used so judges can run a REAL live Gemini + Tavily investigation without risking private bills.
    """
    today = get_today_india()
    purchase_date = (today - timedelta(days=182)).isoformat()

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title="SYNTHETIC SAMPLE INVOICE - ClaimPilot AI",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TitleDark",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#111310"),
        spaceAfter=4,
    )
    banner_style = ParagraphStyle(
        "Banner",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#92400E"),
        backColor=colors.HexColor("#FFFBEB"),
        borderPadding=6,
        spaceAfter=12,
    )
    normal = ParagraphStyle("Norm", parent=styles["Normal"], fontSize=10, leading=14)
    bold = ParagraphStyle("Bold", parent=styles["Normal"], fontSize=10, fontName="Helvetica-Bold", leading=14)

    story = [
        Paragraph("TAX INVOICE (SYNTHETIC SAMPLE)", title_style),
        Paragraph(
            "SYNTHETIC DEMONSTRATION DOCUMENT — Fictional seller, invoice number, and customer details. "
            "Not a real purchase receipt.",
            banner_style,
        ),
        Spacer(1, 6),
        Table(
            [
                [
                    Paragraph("<b>Seller:</b><br/>Deccan Electronics Pvt. Ltd.<br/>MG Road, Bengaluru, Karnataka 560001<br/>GSTIN: 29SYNTH0000A1Z5 (Fictional)", normal),
                    Paragraph(f"<b>Invoice No:</b> SAMPLE-INV-2026-0418<br/><b>Purchase Date:</b> {purchase_date}<br/><b>Place of Supply:</b> Karnataka, India<br/><b>Payment Mode:</b> UPI (Synthetic)", normal),
                ]
            ],
            colWidths=[92 * mm, 82 * mm],
            style=TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("BOX", (0, 0), (-1, -1), 0.7, colors.HexColor("#CBD2C4")),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E6DE")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F6F7F3")),
                ("PADDING", (0, 0), (-1, -1), 8),
            ]),
        ),
        Spacer(1, 14),
        Paragraph("<b>Itemized Purchase Details</b>", bold),
        Spacer(1, 4),
        Table(
            [
                ["Item Description", "Model / SKU", "Qty", "Amount (INR)"],
                [
                    "Samsung Galaxy S24 5G Smartphone\n(8GB RAM, 256GB Storage, Onyx Black)\nIMEI/Serial: SYNTH-358901234567890",
                    "SM-S921B/DS",
                    "1",
                    "INR 74,999.00",
                ],
                [
                    "Samsung 25W USB-C Power Adapter\n(Separate accessory line item)",
                    "EP-T2510NBEGIN",
                    "1",
                    "INR 1,299.00",
                ],
                ["", "", "Total", "INR 76,298.00"],
            ],
            colWidths=[88 * mm, 38 * mm, 14 * mm, 34 * mm],
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#111310")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#C5F467")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("GRID", (0, 0), (-1, -2), 0.5, colors.HexColor("#CBD2C4")),
                ("LINEABOVE", (0, -1), (-1, -1), 1.0, colors.HexColor("#111310")),
                ("FONTNAME", (2, -1), (-1, -1), "Helvetica-Bold"),
                ("ALIGN", (2, 0), (-1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]),
        ),
        Spacer(1, 14),
        Paragraph("<b>Warranty Information Printed on Invoice</b>", bold),
        Spacer(1, 4),
        Paragraph(
            "Manufacturer Limited Warranty: 12 months standard warranty on handset from date of purchase "
            "subject to official Samsung India warranty terms and authorised service centre inspection. "
            "Separate accessory warranty terms may apply.",
            normal,
        ),
        Spacer(1, 18),
        Paragraph(
            "<font color='#73796F' size='8.5'>Generated strictly for testing and hackathon demonstration of ClaimPilot AI.</font>",
            normal,
        ),
    ]
    doc.build(story)
    return buf.getvalue()
