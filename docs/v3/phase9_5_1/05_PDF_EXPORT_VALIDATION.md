# PDF Export Validation

> TRINETRA v3.0 — Phase 9.5.1 | Measured `2026-12-29T08:38:08Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

Installed `reportlab==5.2.0` into `.venv` via `D:\TRINETRA\tmp\pip_cache` and recorded in `requirements.txt`. Portrait/rich PDF: `{"page_count": 1, "signature_ok": true, "font_used": "TrinetraUnicode", "unicode_capable": true, "landscape": true, "conversion_class": "REPORT_ONLY"}`. Wide landscape PDF: `{"status": "OK", "page_count": 2, "row_count": 45, "size_bytes": 33532, "landscape": true, "output_sha256": "9a85b5a2e33468071275be23867825780a5d50a83c1b3080e791e07eb45f2655"}`. Visually inspected pages 1–2: header, branding, chart, repeated navy header, secret/email redaction, page numbers verified. Honest Devanagari note: ReportLab lacks HarfBuzz shaping so combining matra reordering occurs visually while UTF-8 codepoints remain intact.
