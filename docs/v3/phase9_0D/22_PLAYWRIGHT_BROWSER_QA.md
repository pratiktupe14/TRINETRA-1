# 22 — Headless Playwright Browser QA Report

- **Browser:** System Chrome (headless, single-tab, `1440×900`, `--disable-dev-shm-usage --no-sandbox`).
- **Servers:** Isolated FastAPI backend (`127.0.0.1:8000`) + lightweight Vite preview (`127.0.0.1:5173`).
- **Result:** **`8/8` passed**, **`0` console errors**, **`0` page errors**, **`0` failed `/api/v3/data-engineering/*` requests**.
- Screenshots saved locally outside Git (`artifacts/phase9_0d_screenshots/`).

| Page ID | Nav Label | Rendered Text Chars | Status |
|---|---|---:|---|
| `de_overview` | DE Overview | 2,881 | PASS |
| `de_processing_centre` | Processing Centre | 5,919 | PASS |
| `de_schema_explorer` | DE Schema Explorer | 3,804 | PASS |
| `de_quality_dashboard` | Data Quality | 2,793 | PASS |
| `de_parquet_explorer` | Parquet Explorer | 2,868 | PASS |
| `de_feature_workspace` | Feature Workspace | 2,830 | PASS |
| `de_analytics_explorer` | Analytics Explorer | 2,996 | PASS |
| `de_provenance_history` | Provenance History | 2,991 | PASS |
