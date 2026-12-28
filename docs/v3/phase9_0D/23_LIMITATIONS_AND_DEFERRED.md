# 23 — Honest Limitations & Deferred Items

- **Sample-Only Conversions:** Only 7 representative bounded samples (`19,867` rows, `218,614` bytes Parquet) were converted due to constrained free RAM (`1.62 GB`) and tight system drive headroom (`2.46 GB`). Full-corpus Parquet conversion of multi-GB archives (AIOps 2020, LANL, CICIoT2023, Edge-IIoTset) is deferred.
- **Compression Ratio Caveat:** For `vuln_first_epss` and `ti_mitre_d3fend` (`BOUNDED_SAMPLE_5000_ROWS`), reported ratios divide full raw file size by 5,000-row Parquet output and do NOT represent full-dataset compression ratios.
- **MITRE D3FEND Duplicates:** The generic first-3-column mapping projected `4,917 / 5,000` duplicate tuples. A relation-preserving schema is deferred to a subsequent phase.
- **No ML Training / Promotion:** Zero models were trained, tuned, or promoted. Domain A (280-D) and Domain B (65-D CTU-13) remain isolated.
- **PostgreSQL Server:** Remains unconfigured/not installed locally (no silent installation performed).
- **Mutating Job Lifecycle Execution:** `/api/v3/data-engineering/jobs/start` queues bounded checkpoint records safely in `de_jobs.sqlite` with mandatory operator auth (`401`); background worker execution over raw multi-GB archives is deferred.
