"""Professional ReportLab PDF exporter for TRINETRA v3.0 Phase 9.5.1.

Supports:
- TRINETRA light enterprise branding & confidentiality banner
- Unicode font registration (Nirmala.ttc for Latin + Devanagari Hindi/Marathi, fallback Arial/Helvetica)
- Automatic landscape orientation for wide tables (>6 columns)
- Repeated table headers (`repeatRows=1`), wrapped cells (zero silent clipping)
- Page X of Y numbering, summary statistics, data quality indicators, vector bar chart
- Privacy redaction, bounded pagination, SHA-256 checksum & honest limitations disclosure
"""

from __future__ import annotations

import hashlib
import html
import time
from pathlib import Path
from typing import Any

from shield_rca.v3.network_intelligence.privacy import redact_str

try:
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.shapes import Drawing
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    REPORTLAB_OK = True
except Exception:
    REPORTLAB_OK = False

_REGISTERED_FONT: str | None = None


def _ensure_unicode_font() -> tuple[str, bool]:
    global _REGISTERED_FONT
    if not REPORTLAB_OK:
        return "Helvetica", False
    if _REGISTERED_FONT:
        return _REGISTERED_FONT, _REGISTERED_FONT != "Helvetica"
    candidates = [
        (r"C:\Windows\Fonts\Nirmala.ttc", "TrinetraUnicode", 0),
        (r"C:\Windows\Fonts\arial.ttf", "TrinetraArial", None),
        (r"C:\Windows\Fonts\segoeui.ttf", "TrinetraSegoe", None),
    ]
    for fp, fname, sub_idx in candidates:
        p = Path(fp)
        if not p.exists():
            continue
        try:
            if sub_idx is not None:
                pdfmetrics.registerFont(TTFont(fname, str(p), subfontIndex=sub_idx))
            else:
                pdfmetrics.registerFont(TTFont(fname, str(p)))
            _REGISTERED_FONT = fname
            return fname, True
        except Exception:
            continue
    _REGISTERED_FONT = "Helvetica"
    return "Helvetica", False


if REPORTLAB_OK:
    class _NumberedCanvas(canvas.Canvas):
        def __init__(self, *args: Any, confidentiality: str = "", **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self._saved_page_states: list[dict[str, Any]] = []
            self._confidentiality = confidentiality

        def showPage(self) -> None:
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            total = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self._draw_footer(total)
                super().showPage()
            super().save()

        def _draw_footer(self, total_pages: int) -> None:
            w, _h = self._pagesize
            self.saveState()
            self.setStrokeColor(colors.HexColor("#CBD5E1"))
            self.setLineWidth(0.5)
            self.line(14 * mm, 12 * mm, w - 14 * mm, 12 * mm)
            self.setFont("Helvetica", 7.5)
            self.setFillColor(colors.HexColor("#475569"))
            self.drawString(14 * mm, 8 * mm, f"TRINETRA v3.0 • {self._confidentiality}")
            self.drawRightString(w - 14 * mm, 8 * mm, f"Page {self._pageNumber} of {total_pages}")
            self.restoreState()


def _safe_para_text(val: Any, *, redact: bool = True, max_len: int = 180) -> str:
    s = "" if val is None else str(val)
    if redact:
        s = redact_str(s)
    if len(s) > max_len:
        s = s[: max_len - 1] + "…"
    return html.escape(s, quote=False)


def export_pdf_report(
    rows: list[dict[str, Any]],
    *,
    out_path: Path,
    title: str = "TRINETRA Network Intelligence Report",
    source_id: str = "unspecified",
    dataset_version: str = "v3.0",
    filters_applied: str = "none",
    selected_columns: list[str] | None = None,
    confidentiality: str = "INTERNAL RESEARCH — SAFE_MODE=True",
    audit_ref: str = "N/A",
    redact: bool = True,
    max_rows: int = 500,
    column_stats: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if not REPORTLAB_OK:
        return {"status": "DEPENDENCY_MISSING", "format": "pdf", "note": "reportlab is not installed."}

    font_name, unicode_ok = _ensure_unicode_font()
    cols = selected_columns if selected_columns else (list(rows[0].keys()) if rows else [])
    use_landscape = len(cols) > 6
    pagesize = landscape(A4) if use_landscape else A4
    page_w, _page_h = pagesize
    margin = 14 * mm
    usable_w = page_w - 2 * margin

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_suffix(".pdf.tmp")

    styles = getSampleStyleSheet()
    s_title = ParagraphStyle("TrinetraTitle", parent=styles["Heading1"], fontName=font_name, fontSize=14, leading=18, textColor=colors.HexColor("#0F172A"))
    s_sub = ParagraphStyle("TrinetraSub", parent=styles["Normal"], fontName=font_name, fontSize=8.5, leading=12, textColor=colors.HexColor("#334155"))
    s_cell = ParagraphStyle("TrinetraCell", parent=styles["Normal"], fontName=font_name, fontSize=7, leading=9, textColor=colors.HexColor("#0F172A"))
    s_head = ParagraphStyle("TrinetraHead", parent=styles["Normal"], fontName=font_name, fontSize=7, leading=9, textColor=colors.white)
    s_h2 = ParagraphStyle("TrinetraH2", parent=styles["Heading2"], fontName=font_name, fontSize=10, leading=13, textColor=colors.HexColor("#1E293B"))

    gen_ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    bounded_rows = rows[: max(1, min(int(max_rows), 2000))]
    truncated = len(rows) > len(bounded_rows)

    story: list[Any] = [
        Paragraph(_safe_para_text(title, redact=False, max_len=140), s_title),
        Paragraph(
            f"<b>Classification:</b> {html.escape(confidentiality)} &nbsp;|&nbsp; "
            f"<b>Generated:</b> {gen_ts} &nbsp;|&nbsp; "
            f"<b>Audit Ref:</b> {html.escape(audit_ref)}",
            s_sub,
        ),
        Spacer(1, 3 * mm),
    ]

    meta_tbl = Table(
        [
            [
                Paragraph(f"<b>Source:</b> {html.escape(source_id)}", s_cell),
                Paragraph(f"<b>Dataset Version:</b> {html.escape(dataset_version)}", s_cell),
                Paragraph(f"<b>Rows Rendered:</b> {len(bounded_rows)} / {len(rows)}", s_cell),
                Paragraph(f"<b>Orientation:</b> {'Landscape' if use_landscape else 'Portrait'}", s_cell),
            ],
            [
                Paragraph(f"<b>Filters:</b> {html.escape(filters_applied[:80])}", s_cell),
                Paragraph(f"<b>Columns:</b> {len(cols)}", s_cell),
                Paragraph(f"<b>Redaction:</b> {'ENABLED' if redact else 'DISABLED'}", s_cell),
                Paragraph(f"<b>Font:</b> {font_name} (Unicode={unicode_ok})", s_cell),
            ],
        ],
        colWidths=[usable_w / 4.0] * 4,
    )
    meta_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#CBD5E1")),
        ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F0")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    story.extend([meta_tbl, Spacer(1, 4 * mm)])

    # Optional vector bar chart summarizing null/unique counts per column
    if column_stats:
        chart_stats = column_stats[:8]
        d = Drawing(usable_w, 95)
        bc = VerticalBarChart()
        bc.x = 32
        bc.y = 20
        bc.height = 60
        bc.width = usable_w - 50
        bc.data = [[int(cs.get("unique_count", 0)) for cs in chart_stats]]
        bc.categoryAxis.categoryNames = [str(cs.get("column", ""))[:10] for cs in chart_stats]
        bc.categoryAxis.labels.fontSize = 6.5
        bc.valueAxis.valueMin = 0
        bc.valueAxis.labels.fontSize = 6.5
        bc.bars[0].fillColor = colors.HexColor("#2563EB")
        d.add(bc)
        story.append(Paragraph("Column Uniqueness Summary", s_h2))
        story.append(d)
        story.append(Spacer(1, 3 * mm))

    story.append(Paragraph("Exported Records (Presentation Report — NOT Lossless Structured Interchange)", s_h2))
    story.append(Spacer(1, 1.5 * mm))

    if cols:
        col_w = usable_w / max(1, len(cols))
        tbl_data = [[Paragraph(_safe_para_text(c, redact=False, max_len=36), s_head) for c in cols]]
        for r in bounded_rows:
            tbl_data.append([Paragraph(_safe_para_text(r.get(c), redact=redact), s_cell) for c in cols])
        t = Table(tbl_data, colWidths=[col_w] * len(cols), repeatRows=1)
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A8A")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 3),
            ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ("TOPPADDING", (0, 0), (-1, -1), 2.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ]))
        story.append(t)
    else:
        story.append(Paragraph("No records matched the active filters.", s_sub))

    limitations = [
        "PDF is a REPORT_ONLY presentation format; use Parquet, JSONL, or CSV for structured machine round-trips.",
        "Devanagari glyph shaping depends on ReportLab TTFont capabilities; codepoints are preserved verbatim in PDF text layer.",
    ]
    if truncated:
        limitations.append(f"Row display bounded to first {len(bounded_rows)} of {len(rows)} records to prevent unbounded PDF generation.")

    story.append(Spacer(1, 4 * mm))
    story.append(Paragraph("Data Quality & Export Limitations", s_h2))
    for lim in limitations:
        story.append(Paragraph(f"• {html.escape(lim)}", s_sub))

    def _canvas_factory(*args: Any, **kwargs: Any) -> Any:
        return _NumberedCanvas(*args, confidentiality=confidentiality, **kwargs)

    doc = SimpleDocTemplate(
        str(tmp_path),
        pagesize=pagesize,
        leftMargin=margin,
        rightMargin=margin,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=title,
        author="TRINETRA v3.0",
    )
    try:
        doc.build(story, canvasmaker=_canvas_factory)
        tmp_path.replace(out_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise

    raw = out_path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    # Count pages directly from PDF /Type /Page markers
    page_count = max(1, raw.count(b"/Type /Page\n") + raw.count(b"/Type /Page\r") + raw.count(b"/Type /Page/") - raw.count(b"/Type /Pages"))
    return {
        "status": "OK",
        "format": "pdf",
        "path": str(out_path),
        "row_count": len(bounded_rows),
        "source_total_rows": len(rows),
        "truncated": truncated,
        "page_count": page_count,
        "size_bytes": len(raw),
        "output_sha256": sha,
        "signature_ok": raw.startswith(b"%PDF-"),
        "font_used": font_name,
        "unicode_capable": unicode_ok,
        "landscape": use_landscape,
        "redacted": redact,
        "conversion_class": "REPORT_ONLY",
        "limitations": limitations,
    }
