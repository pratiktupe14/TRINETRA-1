# Phase 9.19.6 — 39 Release Security & 40 License/SBOM Review

- **Embedded secrets / DBs / excluded libs:** `0` in `phase9_19_5` distribution (`forbidden_hits_count: 0`, `scapy`/`psycopg*` excluded).
- **New security catch (`DEF-9196-03`):** 9 v2 SQLite routes created DBs under `_internal/artifacts/` when hit without env overrides → **FIXED** in `backend_manager.py` (all 9 isolated to `data_root/databases/`).
- **SBOM:** `129` CycloneDX components (`ad6e3f654543b375bb446cc1db09dd215cb8923448f9e19a6bc1fa88b47d2011`).
- **Legal & signing:** **`LICENSE_REVIEW_PENDING = TRUE`**, **`CODE_SIGNING_VERIFIED = FALSE`** (`UNSIGNED_RESEARCH_PREVIEW`, `SIGNING_PENDING`).
