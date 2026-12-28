# 12 — OSV Dependency Intelligence
- **PyPI (`BOUNDED_SAMPLE`):** `2,000` advisories, `3,649` affected package ranges (`9,805,333 B` -> `225,547 B` Parquet).
- **npm (`BOUNDED_SAMPLE`):** `2,000` advisories, `2,837` affected package ranges (`6,553,410 B` -> `210,670 B` Parquet).
- Uses PEP 503 name normalization + `compare_versions_ecosystem()` (PEP 440 / SemVer). No package installation or execution.
