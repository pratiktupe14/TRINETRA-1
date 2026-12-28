# 02 — Phase 9.1 Reconciliation
- **NVD 2025 Annual Added:** `45,782` CVEs (`70,193` true CVSS + `42,434` separated SSVC). Annual coverage upgraded `2/25 -> 3/25` (`2003`, `2024`, `2025`).
- **CVSS / SSVC Separation:** NVD 2024 reconciled (`63,360` true CVSS vs `38,294` `ssvcV203`); NVD 2025 writes separate Parquet tables (`nvd_2025_cvss_assessments.parquet` and `nvd_2025_ssvc_assessments.parquet`).
- **NVD Deduplication (Exp F):** `92,159` raw rows across 2024+2025+modified -> **`92,043` unique CVEs**.
- **ATT&CK Enterprise Added:** `4,781` entities, `21,993` relationships (`FULL_DATASET`).
