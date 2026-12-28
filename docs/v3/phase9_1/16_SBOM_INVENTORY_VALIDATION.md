# 16 — SBOM & Inventory Validation
`sbom_import.py` accepts CycloneDX JSON (reusing Phase 7.4 format), SPDX JSON, and TRINETRA inventory JSON. Enforces `5 MB` size cap, `5,000` component cap, deduplication, and explicit `SYNTHETIC_FIXTURE` vs `AUTHORIZED_OPERATIONAL_INVENTORY` labeling.
