# PDF Dependency Disclosure

> TRINETRA v3.0 — Phase 9.5 | Generated from measured run `2026-12-29T06:58:28Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

`reportlab` is NOT installed in `.venv`. PDF export honestly returns `DEPENDENCY_MISSING`; HTML summary + CSV/TSV/JSON/JSONL/Parquet/XLSX (`openpyxl 3.1.5`) are fully operational.
