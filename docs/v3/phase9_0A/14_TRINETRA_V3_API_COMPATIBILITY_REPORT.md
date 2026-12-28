# TRINETRA v3.0 — API Compatibility Report

- **Fresh Isolated OpenAPI Inventory:** **`260` unique paths**, **`265` HTTP method-path operations**, across **`27` modules** in `configs/api/`.
- **Compatibility Policy:** Preserve all existing `/api/v1/*` and v2.0 routes backward-compatibly; version new v3.0 endpoints cleanly with Pydantic schemas and mandatory operator authentication on mutating routes.
- **Known Startup Notice:** Importing `configs/api/main.py` logs a non-fatal warning when optional Supabase credentials are absent (offline SQLite mode operates normally).
