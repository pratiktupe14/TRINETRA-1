# Security & Privacy Review

- **DEF-04 (P1) fixed:** Standalone secret column values (`secret`, `token`, `password`, `api_key`, etc.) and token prefixes (`sk-`, `ghp_`, `AKIA`) now redacted in Universal Viewer across CSV/TSV/JSON/HTML.
- **DEF-02 (P2) fixed:** Spreadsheet formula injection neutralized in frontend `exportRowsToCsv()`.
- `SAFE_MODE=True`, `HOST_DISABLED`, `AUTO_RETRAIN_ENABLED=False`, `PRODUCTION_PROMOTION_ENABLED=False`, `GUEST_EXECUTION_ENABLED=False` preserved.
