# TRINETRA v2.0 — SBOM Generation Report (Phase 7.4)

- **Format:** CycloneDX `1.5` JSON (`bomFormat: "CycloneDX"`, `specVersion: "1.5"`)
- **Generator:** `generate_cyclonedx_sbom()` in `src/shield_rca/v2/code_security/scanners.py`
- **Persistence:** Stored per scan in isolated `code_security.db` and served via `GET /api/v1/code-security/sboms`
- **Fixture Result:** `3` components captured with `name`, `version`, `ecosystem`, `scope`, and `manifest`.
