# 17 — Version Matching Validation
Experiment H verified ecosystem-aware version semantics (reusing `semantic_schemas.compare_versions_ecosystem()`):
- `PyPI 2.31.0` in `[0, 2.32.0)` -> `AFFECTED`
- `npm 1.10.0` vs `[1.0.0, 1.2.0)` -> `NOT_AFFECTED` (never misordered lexicographically!)
- `npm 2.0.0-alpha1` vs `[0, 2.0.0)` -> `AFFECTED`
- Missing version -> `UNKNOWN_VERSION`
- Unsupported ecosystem -> `UNSUPPORTED_ECOSYSTEM`
- Withdrawn advisory -> `NOT_AFFECTED`
