# 05 — Dataset Adapter Catalog (30 Adapters)

`src/shield_rca/v3/data_engineering/adapters.py` catalogs **30 adapters** across **6 domains**:

- **Network Security (4):** `net_ciciot2023`, `net_edge_iiotset`, `net_ctu13`, `net_cicids_ext` (`LEGACY_READ_ONLY`).
- **Identity Security (5):** `id_lanl_auth`, `id_lanl_proc`, `id_lanl_flows`, `id_lanl_dns`, `id_lanl_redteam` (`STREAMING`).
- **System Intelligence (9):** LogHub Windows/Linux/Apache/OpenSSH/OpenStack/HDFS/Hadoop/BGL (`SAMPLE_PARQUET_READY`) and AIOps 2020 (`BOUNDED_SAMPLE_ONLY`).
- **Vulnerability Intelligence (6):** NVD 2.0, OSV PyPI, OSV npm, CISA KEV (`SAMPLE_PARQUET_READY`), FIRST EPSS, CISA Vulnrichment.
- **Threat Intelligence (4):** MITRE ATT&CK, MITRE D3FEND (`SAMPLE_PARQUET_READY`), MITRE CWE, MITRE CAPEC.
- **Code Security (2):** `code_owasp_py`, `code_juliet` (`NO_EXECUTION` — strictly isolated static source; job start API refuses execution with `HTTP 400`).
