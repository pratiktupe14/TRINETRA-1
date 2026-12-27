# TRINETRA v2.0 — Phase 7.6 Containment Architecture

- **Branch:** `develop` (baseline `ca11475`, `main` & `v1.0.0` preserved at `12199be`)
- **Mode:** `SAFE_MODE=True` · explicit endpoint enrollment · `25`-check fail-closed `GuardianEndpointIsolationPolicy` · `ACTUAL_APPLICATION_FIXTURE_CONTAINMENT` only · physical-host isolation disabled (`REAL_ENDPOINT_ISOLATION_VALIDATION_PENDING`)
- **Persistence:** Isolated WAL SQLite `artifacts/containment/containment.db` (overridable via `TRINETRA_CONTAINMENT_DB_PATH`)
- **API:** `/api/v1/containment/*` (`9` read-only GETs, `7` operator-auth POSTs returning `HTTP 401` unauthenticated)
- **Frontend:** `5` new light-theme pages (`54` total operational modules)

![Containment Architecture](containment_architecture.svg)
