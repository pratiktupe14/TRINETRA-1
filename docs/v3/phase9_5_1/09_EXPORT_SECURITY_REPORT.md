# Export Security Report

> TRINETRA v3.0 — Phase 9.5.1 | Measured `2026-12-29T08:38:08Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

Verified protections against formula injection (`=`, `+`, `-`, `@`, `\t`, `\r`), HTML XSS, macro extensions (`.xlsm/.xlsb/.docm/.pptm`), symlinks & Windows NTFS junctions (`FILE_ATTRIBUTE_REPARSE_POINT`), path traversal (`..`), protected files (`cyberheal.db`, `.env`), oversized uploads (>25 MB), unauthorized export/download (HTTP `401`), and raw path leakage (opaque IDs only).
