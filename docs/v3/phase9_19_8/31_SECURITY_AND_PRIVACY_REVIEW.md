# Phase 9.19.8 — 31 Security & Privacy Review

- `SAFE_MODE=True`, `HOST_DISABLED`, `COLLECTION_DISABLED`, `ACCOUNT_MUTATION_DISABLED`, `PRODUCTION_PATCHING_DISABLED`.
- Zero secrets or private keys in frozen `_internal/` (`certifi/cacert.pem` only).
- Sanitized `HTTP 503` prevents path/traceback disclosure in AR reconciliation & offline `/incidents`.
