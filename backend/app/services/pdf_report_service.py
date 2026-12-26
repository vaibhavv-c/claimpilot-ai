from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Optional
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.schemas.claim import ClaimReportResponse
from app.utils.source_format import extract_clean_domain, format_source_title, is_safe_http_url

# Register locally bundled Bitstream Vera TTF family (cross-platform: macOS/Windows/Linux/Render)
# Permissive license; supports em-dash, en-dash, curly quotes, apostrophes, and accented Latin chars.
_FONTS_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_FONTS_REGISTERED = False
_FONT_REG = "CPVera"
_FONT_BOLD = "CPVera-Bold"
_FONT_ITAL = "CPVera-Italic"
_FONT_BI = "CPVera-BoldItalic"


def _ensure_fonts_registered() -> None:
    global _FONTS_REGISTERED
    if _FONTS_REGISTERED:
        return
    mapping = [
        (_FONT_REG, "Vera.ttf"),
        (_FONT_BOLD, "VeraBd.ttf"),
        (_FONT_ITAL, "VeraIt.ttf"),
        (_FONT_BI, "VeraBI.ttf"),
    ]
    for font_name, filename in mapping:
        fp = _FONTS_DIR / filename
        if fp.exists():
            pdfmetrics.registerFont(TTFont(font_name, str(fp)))
    pdfmetrics.registerFontFamily(
        _FONT_REG,
        normal=_FONT_REG,
        bold=_FONT_BOLD,
        italic=_FONT_ITAL,
        boldItalic=_FONT_BI,
    )
    _FONTS_REGISTERED = True


# Independent print-friendly white-page palette (NEVER follows dark UI theme)
_INK = colors.HexColor("#111111")
_MUTED = colors.HexColor("#4B5056")
_BORDER = colors.HexColor("#D2D6DC")
_TH_BG = colors.HexColor("#F2F4F6")
_NOTICE_BG = colors.HexColor("#F8F9FA")
_LINK_COLOR = "#1A4D8F"

# Strip invisible formatting characters (U+200B zero-width space, BOM, soft hyphen, word joiner)
# from DISPLAY text only — never mutating actual hyperlink destination URLs.
_INVISIBLE_CHARS_RE = re.compile(r"[\u200b\u200c\u200d\u2060\ufeff\u00ad]")


def _safe(text: object, fallback: str = "Not confirmed") -> str:
    if text is None:
        return fallback
    s = str(text)
    s = _INVISIBLE_CHARS_RE.sub("", s)
    s = s.replace("\u00a0", " ").strip()
    if not s:
        return fallback
    # Vera.ttf covers Latin-1 + typographic dashes/quotes cleanly; INR replaces U+20B9 (absent in Vera)
    s = s.replace("₹", "INR ")
    # Replace characters outside the embedded Vera glyph set cleanly without deleting valid Latin/Unicode punctuation
    return escape(s)


def _safe_url_attr(url: str) -> str:
    clean = _INVISIBLE_CHARS_RE.sub("", str(url or "").strip())
    return escape(clean, {'"': "&quot;", "'": "&apos;"})


class _ProfessionalNumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        _ensure_fonts_registered()
        total = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self._draw_footer(total)
            super().showPage()
        super().save()

    def _draw_footer(self, total: int):
        self.saveState()
        self.setStrokeColor(_BORDER)
        self.setLineWidth(0.5)
        self.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
        self.setFont(_FONT_REG, 7.8)
        self.setFillColor(_MUTED)
        self.drawString(18 * mm, 8.8 * mm, "ClaimPilot AI — Warranty Claim Assessment Report")
        self.drawRightString(A4[0] - 18 * mm, 8.8 * mm, f"Page {self._pageNumber} of {total}")
        self.restoreState()


def generate_claim_report_pdf(
    report: ClaimReportResponse,
    *,
    claimant: Optional[dict] = None,
    version_number: int = 1,
    theme: str = "light",  # retained for backward API compatibility; ignored for print-friendly white export
) -> bytes:
    """
    Generate an independent, professional, print-friendly A4 portrait Warranty Claim Report PDF.
    Uses bundled Bitstream Vera Unicode TTF fonts (no zero-width space black squares),
    compact readable citations with clickable 'View Source' links preserving full original URLs,
    and clean pagination with Sections A–G.
    """
    _ = theme
    _ensure_fonts_registered()

    buf = io.BytesIO()
    content_width = A4[0] - 36 * mm  # 174mm printable width

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=19 * mm,
        title=f"Warranty Claim Report - {report.claim_reference}",
        author="ClaimPilot AI",
    )

    def _paint_white_page(c, _doc):
        c.saveState()
        c.setFillColor(colors.white)
        c.rect(0, 0, A4[0], A4[1], fill=1, stroke=0)
        c.restoreState()

    styles = getSampleStyleSheet()
    kicker = ParagraphStyle(
        "DocKicker",
        parent=styles["Normal"],
        fontName=_FONT_BOLD,
        fontSize=8.0,
        leading=11,
        textColor=_MUTED,
        spaceAfter=2,
    )
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName=_FONT_BOLD,
        fontSize=20,
        leading=25,
        textColor=_INK,
        spaceAfter=4,
    )
    meta_style = ParagraphStyle(
        "DocMeta",
        parent=styles["Normal"],
        fontName=_FONT_REG,
        fontSize=8.5,
        leading=12,
        textColor=_MUTED,
    )
    sec_h = ParagraphStyle(
        "SecH",
        parent=styles["Heading2"],
        fontName=_FONT_BOLD,
        fontSize=11.5,
        leading=15,
        textColor=_INK,
        spaceBefore=13,
        spaceAfter=5,
        keepWithNext=True,
    )
    sub_h = ParagraphStyle(
        "SubH",
        parent=styles["Normal"],
        fontName=_FONT_BOLD,
        fontSize=9.2,
        leading=12.5,
        textColor=_INK,
        spaceBefore=6,
        spaceAfter=2.5,
        keepWithNext=True,
    )
    body = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontName=_FONT_REG,
        fontSize=9.2,
        leading=13.5,
        textColor=_INK,
        spaceAfter=4,
    )
    small = ParagraphStyle(
        "Small",
        parent=styles["Normal"],
        fontName=_FONT_REG,
        fontSize=8.0,
        leading=11.5,
        textColor=_MUTED,
    )
    cell_lbl = ParagraphStyle(
        "CellLbl",
        parent=styles["Normal"],
        fontName=_FONT_BOLD,
        fontSize=8.0,
        leading=11.2,
        textColor=_MUTED,
    )
    cell_val = ParagraphStyle(
        "CellVal",
        parent=styles["Normal"],
        fontName=_FONT_REG,
        fontSize=8.4,
        leading=12,
        textColor=_INK,
    )
    th_style = ParagraphStyle(
        "Th",
        parent=styles["Normal"],
        fontName=_FONT_BOLD,
        fontSize=8.2,
        leading=11.2,
        textColor=_INK,
    )
    note_style = ParagraphStyle(
        "Note",
        parent=styles["Normal"],
        fontName=_FONT_REG,
        fontSize=8.2,
        leading=12,
        textColor=_MUTED,
        backColor=_NOTICE_BG,
        borderColor=_BORDER,
        borderWidth=0.5,
        borderPadding=6,
    )

    def _kv_table(rows):
        return Table(
            rows,
            colWidths=[content_width * 0.19, content_width * 0.31, content_width * 0.19, content_width * 0.31],
            splitByRow=1,
            style=TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.45, _BORDER),
                ("BACKGROUND", (0, 0), (0, -1), _TH_BG),
                ("BACKGROUND", (2, 0), (2, -1), _TH_BG),
                ("BACKGROUND", (1, 0), (1, -1), colors.white),
                ("BACKGROUND", (3, 0), (3, -1), colors.white),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
            ]),
        )

    inv = report.product_details
    iss = report.reported_issue
    w = report.warranty_validity
    el = report.preliminary_eligibility

    story = [
        Paragraph("CLAIMPILOT AI", kicker),
        Paragraph("Warranty Claim Assessment Report", title_style),
        Paragraph(
            f"<b>Claim Reference:</b> {_safe(report.claim_reference)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Generated:</b> {_safe(report.report_generated_date)} &nbsp;&nbsp;|&nbsp;&nbsp; "
            f"<b>Version:</b> v{version_number}",
            meta_style,
        ),
        Spacer(1, 5),
        HRFlowable(width="100%", thickness=1.1, color=_INK, spaceAfter=8),
    ]

    if report.is_demo or report.is_synthetic_sample:
        notice = (
            "<b>Notice:</b> This report was generated in Demo Mode using synthetic fixture data, not live policy retrieval."
            if report.is_demo
            else "<b>Notice:</b> The input invoice for this report is a synthetic sample processed via live policy research."
        )
        story.append(Paragraph(notice, note_style))
        story.append(Spacer(1, 5))

    # SECTION A — PRODUCT AND PURCHASE INFORMATION
    price_str = f"{inv.currency or 'INR'} {inv.purchase_price:,.2f}" if inv.purchase_price is not None else "Not confirmed"
    p_rows = [
        [Paragraph("Product Name", cell_lbl), Paragraph(_safe(inv.product_name), cell_val),
         Paragraph("Brand", cell_lbl), Paragraph(_safe(inv.manufacturer or inv.brand), cell_val)],
        [Paragraph("Model Number", cell_lbl), Paragraph(_safe(inv.model_number), cell_val),
         Paragraph("Serial / IMEI", cell_lbl), Paragraph(_safe(inv.serial_number, "Not provided"), cell_val)],
        [Paragraph("Purchase Date", cell_lbl), Paragraph(_safe(inv.purchase_date), cell_val),
         Paragraph("Purchase Price", cell_lbl), Paragraph(_safe(price_str), cell_val)],
        [Paragraph("Seller", cell_lbl), Paragraph(_safe(inv.seller_name), cell_val),
         Paragraph("Invoice Ref", cell_lbl), Paragraph(_safe(inv.invoice_number), cell_val)],
    ]
    if claimant:
        p_rows.append([
            Paragraph("Claimant", cell_lbl), Paragraph(_safe(claimant.get("full_name")), cell_val),
            Paragraph("Email / Region", cell_lbl), Paragraph(f"{_safe(claimant.get('email'))} ({_safe(claimant.get('country'), 'India')})", cell_val),
        ])
    story.append(Paragraph("A. Product and Purchase Information", sec_h))
    story.append(_kv_table(p_rows))

    # SECTION B — REPORTED ISSUE
    story.append(Paragraph("B. Reported Issue", sec_h))
    story.append(Paragraph(f"<b>Customer-reported description:</b> {_safe(iss.description)}", body))
    story.append(Paragraph(
        f"<b>Onset date:</b> {_safe(iss.issue_start_date, 'Not specified')} &nbsp;|&nbsp; "
        f"<b>User-reported physical damage:</b> {_safe(iss.physical_damage)} &nbsp;|&nbsp; "
        f"<b>User-reported liquid damage:</b> {_safe(iss.liquid_damage)} &nbsp;|&nbsp; "
        f"<b>Prior repair:</b> {_safe(iss.previous_repair)}",
        small,
    ))
    story.append(Spacer(1, 2))
    story.append(Paragraph(
        "<i>Note: Statements in this section reflect user-reported descriptions and have not been independently verified by an authorised service centre.</i>",
        small,
    ))

    # SECTION C — WARRANTY STATUS
    story.append(Paragraph("C. Warranty Status", sec_h))
    story.append(_kv_table([
        [Paragraph("Warranty Status", cell_lbl), Paragraph(f"<b>{_safe(w.status)}</b>" + (" (Provisional)" if w.is_provisional else ""), cell_val),
         Paragraph("Duration", cell_lbl), Paragraph(_safe(w.duration_label, "Not verified"), cell_val)],
        [Paragraph("Start Date", cell_lbl), Paragraph(_safe(w.start_date, "Unknown"), cell_val),
         Paragraph("Expiry Date", cell_lbl), Paragraph(_safe(w.end_date, "Unknown"), cell_val)],
        [Paragraph("Warranty Provider", cell_lbl), Paragraph(_safe(inv.warranty_provider or inv.brand), cell_val),
         Paragraph("Region", cell_lbl), Paragraph(_safe(inv.country_region, "India"), cell_val)],
    ]))
    if report.coverage_conditions or report.potential_exclusions:
        cov_txt = "<br/>".join(f"- {_safe(c.statement)}" for c in report.coverage_conditions) or "None extracted from available policy text."
        exc_txt = "<br/>".join(f"- {_safe(x.statement)}" for x in report.potential_exclusions) or "None extracted from available policy text."
        story.append(Spacer(1, 5))
        story.append(Table(
            [
                [Paragraph("Applicable Coverage Conditions", th_style), Paragraph("Potential Exclusions", th_style)],
                [Paragraph(cov_txt, cell_val), Paragraph(exc_txt, cell_val)],
            ],
            colWidths=[content_width * 0.5, content_width * 0.5],
            repeatRows=1,
            splitByRow=1,
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), _TH_BG),
                ("GRID", (0, 0), (-1, -1), 0.45, _BORDER),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]),
        ))

    # SECTION D — PRELIMINARY ASSESSMENT
    story.append(Paragraph("D. Preliminary Assessment", sec_h))
    status_display = str(el.status).replace("_", " ").title()
    story.append(Paragraph(
        f"<b>Preliminary Determination:</b> {_safe(status_display)} &nbsp;&nbsp;|&nbsp;&nbsp; "
        f"<b>Authorised Inspection Required:</b> {'Yes' if el.physical_inspection_required else 'Unconfirmed'}",
        body,
    ))
    story.append(Paragraph(_safe(el.summary), body))
    if el.reasoning:
        story.append(Paragraph("Supporting Analysis", sub_h))
        story.append(Paragraph(_safe(el.reasoning), cell_val))
    if report.missing_information:
        story.append(Paragraph("Missing Information &amp; Uncertainties", sub_h))
        for item in report.missing_information[:6]:
            story.append(Paragraph(f"- {_safe(item)}", small))

    # SECTION E — KEY EVIDENCE AND CITATIONS (compact, human-readable, NO raw URL wrapping or U+200B!)
    story.append(Paragraph("E. Key Evidence and Citations", sec_h))
    seen_urls = set()
    unique_sources = []
    for src in report.source_urls or []:
        key = str(src.url or "").strip().lower().rstrip("/")
        if key and key in seen_urls:
            continue
        if key:
            seen_urls.add(key)
        unique_sources.append(src)

    if unique_sources:
        ev_rows = [[
            Paragraph("Ref", th_style),
            Paragraph("Source Title &amp; Domain", th_style),
            Paragraph("Status", th_style),
            Paragraph("Link", th_style),
        ]]
        for src in unique_sources:
            clean_domain = (src.domain or extract_clean_domain(src.url) or "Unknown domain").strip()
            clean_title = format_source_title(src.title, src.url, clean_domain)
            safe_url = _safe_url_attr(src.url)
            if is_safe_http_url(src.url):
                title_html = f"<link href='{safe_url}' color='#111111'><b>{_safe(clean_title)}</b></link><br/><font color='#4B5056'>{_safe(clean_domain)}</font>"
                link_cell = Paragraph(f"<link href='{safe_url}' color='{_LINK_COLOR}'><b>View Source</b></link>", small)
            else:
                title_html = f"<b>{_safe(clean_title)}</b><br/><font color='#4B5056'>{_safe(clean_domain)}</font>"
                link_cell = Paragraph("N/A", small)

            ev_rows.append([
                Paragraph(f"[{src.citation_index}]", cell_lbl),
                Paragraph(title_html, small),
                Paragraph(_safe(src.verification_status), small),
                link_cell,
            ])

        story.append(Table(
            ev_rows,
            colWidths=[content_width * 0.08, content_width * 0.44, content_width * 0.32, content_width * 0.16],
            repeatRows=1,
            splitByRow=1,
            style=TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), _TH_BG),
                ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ("ALIGN", (3, 0), (3, -1), "CENTER"),
            ]),
        ))
    else:
        story.append(Paragraph("No external warranty policy sources were retrieved for this report.", small))

    # SECTION F — RECOMMENDED NEXT ACTIONS
    story.append(Paragraph("F. Recommended Next Actions", sec_h))
    actions = report.recommended_next_steps or [
        "Contact the manufacturer's official customer support or an authorised service centre.",
        "Keep the original purchase invoice and product serial/IMEI number ready.",
        "Attach supporting photos or videos showing the reported issue when submitting your request.",
    ]
    for i, step in enumerate(actions, start=1):
        story.append(Paragraph(f"{i}. {_safe(step)}", body))

    # SECTION G — IMPORTANT LIMITATIONS
    story.append(Paragraph("G. Important Limitations", sec_h))
    story.append(Paragraph(
        "This document is an AI-assisted preliminary warranty assessment prepared solely from available user-provided "
        "records and retrieved web policy excerpts. Missing, incomplete, or unverified information may materially "
        "affect eligibility. This report does not constitute a binding warranty approval, denial, or legal advice; "
        "final decisions are made exclusively by the manufacturer, warranty provider, or authorised service centre.",
        note_style,
    ))

    doc.build(
        story,
        onFirstPage=_paint_white_page,
        onLaterPages=_paint_white_page,
        canvasmaker=_ProfessionalNumberedCanvas,
    )
    return buf.getvalue()
