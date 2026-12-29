# Formula Injection and XSS Defence

> TRINETRA v3.0 — Phase 9.5 | Generated from measured run `2026-12-29T06:58:28Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

CSV/TSV/XLSX neutralize leading `=`, `+`, `-`, `@`, `\t`, `\r`. HTML export escapes via `html.escape(..., quote=True)`. Secrets/emails redacted before serialization.
