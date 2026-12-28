# 03 — MITRE D3FEND Relation-Preserving Normalization Report

**Source Files:** `d3fend-full-mappings.csv` (`26` columns, `8,744` rows) + `d3fend.csv` (`190` catalog definitions)
**Processing Scope:** `FULL_DATASET`

## Root-Cause Verification
Phase 9.0D's lossy 3-column projection collapsed `5,000` rows into only `83` unique tuples (`4,917` projection-induced duplicates). By switching to full ontology URIs (`def_tactic`, `def_tech`, `def_artifact`, `off_artifact`, `off_tech`, `off_tactic`) and explicit predicates (`def_tactic_rel`, `def_artifact_rel`, `off_artifact_rel`, `off_tactic_rel`), Phase 9.0E produces:

- **`d3fend_entities.parquet`:** **`824` distinct entities**, **`0` exact entity duplicates**, **`10` distinct entities sharing identical labels** (preserved cleanly!).
- **`d3fend_relationships.parquet`:** **`43,720` relationship assertions**, **`1,430` distinct `(src, predicate, tgt)` edges** (`42,290` legitimately repeated source assertions from the denormalized join CSV — NOT blindly deleted!).
- **Referential Integrity:** **`0` dangling internal references**, **`0` external references** (`referential_integrity_ok = true`).
- **Equivalent-Scope Compression:** `7,365,818 B` consumed -> `318,055 B` ZSTD Parquet (**`23.159×`**), `142,578.3 rows/sec`.
- **Advisory Boundary:** D3FEND relationships remain strictly advisory and never authorize host remediation.
