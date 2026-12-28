# 20 — Operational Runbook & Future Scaling

## Running Sample Conversions
Set `TMP`/`TEMP` to the data drive, ensure `PYTHONPATH=src;configs`, and run bounded adapters writing exclusively to `<DATASET_ROOT>/12_processed/parquet/`.

## Scaling to Full Corpora (Future Phases)
- **Full LANL / CICIoT2023 / Edge-IIoTset / AIOps 2020:** Execute one dataset at a time with chunked batch generators, checkpointing every batch into `de_jobs.sqlite`, and strict RAM/disk preflight checks before starting.
- **MITRE D3FEND:** Introduce a relation-preserving multi-column schema in Phase 9.0E+ to eliminate the 4,917 projected duplicates observed in the generic 3-column sample.
- **Analytical Acceleration:** Upgrade bounded DuckDB summaries to partitioned Parquet datasets (`year=.../domain=...`) once full archives are converted.
