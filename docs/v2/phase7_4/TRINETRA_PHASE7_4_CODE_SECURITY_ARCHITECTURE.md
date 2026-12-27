# TRINETRA v2.0 — Phase 7.4 Code Security & Secure Code Healing Architecture

- **Branch:** `develop` (baseline `57d0a59`, stable `main` & `v1.0.0` preserved at `12199be`)
- **Mode:** `SAFE_MODE=True` · local-only scanning · zero external uploads · no auto-push/merge
- **Persistence:** Isolated WAL SQLite `artifacts/code_security/code_security.db` (overridable via `TRINETRA_CODESEC_DB_PATH`), strictly separate from operational `artifacts/incidents/cyberheal.db`
- **API:** `/api/v1/code-security/*` (`12` read-only GETs, `5` operator-token-authenticated POSTs returning `HTTP 401` unauthenticated)
- **Frontend:** `CODE SECURITY` nav group with `8` light-theme operational React pages (`43` total operational modules)

![Code Security Architecture](code_security_architecture.svg)

## Core Package (`src/shield_rca/v2/code_security/`)

| Module | Responsibility |
|---|---|
| `models.py` | Typed Pydantic contracts (`RepositoryRecord`, `VulnerabilityFinding`, `SecretFinding`, `DependencyComponent`, `PatchProposal`, enums, JSON Schema export) |
| `store.py` | Isolated WAL SQLite storage with finding deduplication and audit trail |
| `scanners.py` | Capability discovery, Python AST + regex SAST, redacted-only secret scanner, manifest parser (`requirements.txt`, `package.json`), CycloneDX `1.5` SBOM generator |
| `guardian_code.py` | `GuardianCodePolicy` with `19` fail-closed checks blocking protected files, test disabling, auth weakening, scanner suppression, unauthorized deps, push/merge, stale commit, tampered hash, missing/expired/revoked approval, duplicate idempotency, and emergency stop |
| `repair.py` | Deterministic diagnosis, template patch generation (`PY-UNSAFE-YAML`, `PY-WEAK-HASH`, `PY-SHELL-TRUE`, `PY-EVAL-EXEC`), isolated copy patch apply + AST syntax check + SAST rescan, and rollback |
| `service.py` | `CodeSecurityService` orchestration singleton |
