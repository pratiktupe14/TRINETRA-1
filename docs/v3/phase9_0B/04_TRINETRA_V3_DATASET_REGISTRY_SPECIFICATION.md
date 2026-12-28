# TRINETRA v3.0 — Dataset Registry Specification

Reads existing `TRINETRA_V3_FINAL_DATASET_REGISTRY.json` & SHA-256 manifest, reconciles live disk presence, excludes `99_unclassified`/`13_reports`/`11_metadata` from usable counts, and separates physical availability from ML training eligibility.
