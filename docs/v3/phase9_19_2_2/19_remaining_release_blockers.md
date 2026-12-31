# Remaining Release Blockers

1. **Hardcoded `D:\TRINETRA` paths** (`54` runtime files across `src/` + `configs/`, `82` in `scripts/`) block cross-machine Windows installation.
2. **Single-pass `pytest -q` environmental/resource failures** (`6` `PAUSED_RESOURCE_GUARD` + `1` `90s` launcher timeout in `task-23044`; standalone checks pass).
3. **Manual screen-reader audit pending** (`MANUAL_SCREEN_READER_PENDING`).
4. **292 page-level buttons** inventoried cleanly, but not all individually clicked end-to-end inside Playwright.
5. **License review** required for `2` `LGPL-3.0-only` + `1` `MPL-2.0` packages and upstream dataset exclusions.
6. **Hardware limits:** `C:` `8.08 GB` free prevents VM provisioning / GPU training; Postgres/Redis/pgvector/S3 `UNCONFIGURED`.
7. **Scientific gate:** Experimental models remain `RESEARCH_ONLY` (unpromoted).
