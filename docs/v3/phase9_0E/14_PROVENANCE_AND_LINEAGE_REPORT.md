# 14 — Provenance & Data Lineage Report

- **Source Integrity (Experiment L):** All **`13/13`** original raw input files verified via pre- and post-processing SHA-256 (`all_unchanged = true`).
- **Mutation Detection (Experiment J):** Isolated fixture mutation accurately detected as `SOURCE_MUTATED`.
- **Lineage Table:** `de_lineage` records job ID, dataset ID, source SHA-256, bytes total & consumed, schema/adapter/transformation versions, processing scope, input/rejected/output counts, output SHA-256, validation JSON, and terminal state.
- **No Sensitive Path Leaks:** API responses expose approved relative Parquet paths only.
- See diagram: [23_dataset_lineage_and_integrity.svg](../diagrams/23_dataset_lineage_and_integrity.svg).
