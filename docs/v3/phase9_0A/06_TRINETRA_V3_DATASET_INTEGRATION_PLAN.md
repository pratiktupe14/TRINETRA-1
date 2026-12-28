# TRINETRA v3.0 — Dataset Integration Plan

Based on the Pre-Phase 9.0 final dataset reconciliation (`393` verified files, `17/17` deferred archives passed full `7z t` CRC, `0` corrupted):

- **Verified Ready:** `NVD 2.0` (`25/25` annual `2002–2026` + `modified`), `CISA KEV`, `FIRST EPSS`, `OSV PyPI/npm`, `CISA Vulnrichment`, `VEX Hub`, `MITRE ATT&CK` (`enterprise`/`mobile`/`ics`), `MITRE D3FEND` (`d3fend.json` + compact `d3fend (1).json` retained), `MITRE CAPEC`, `MITRE CWE`, `MalwareBazaar` metadata, `YARA`, `OWASP Benchmark Python`, `NIST Juliet C/C++ & Java`, `LANL` (`5/5`), `AIOps 2020` (MD5 verified), `LogHub` (`8` suites including verified raw `OpenSSH_2k.log.txt` and `OpenStack_2k.log.txt`), `CTU-13` (scenario 1 local + full external ref), and preprocessed `CICIoT2023`/`Edge-IIoTset` FL subsets.
- **Quarantined (NOT Datasets):** Saved GitHub HTML pages & CSS assets (`312` files) remain isolated in `99_unclassified/`.
- **Pending / Unconfirmed:** `SigmaHQ` (missing); `Elastic Protection Artifacts` (`Unconfirmed 715650.crdownload`, CRC-valid `2,449` entries pending manual rename confirmation).
- **External References (Read-Only):** `CIC-IDS2017`, `CSE-CIC-IDS2018`, full `CTU-13.zip`.
- **Planned Custom Datasets (`PLANNED_NOT_GENERATED`):** `Defensive Intervention`, `Recovery Outcome`, `Authorized Windows Telemetry`, `Authorized Linux Telemetry`.
- **Recommended Future Env Configuration (NOT applied yet):**
  - `TRINETRA_DATASET_ROOT=<dataset_root>`
  - `TRINETRA_BACKUP_ROOT=<backup_root>`
  - `TRINETRA_V3_DATA_ROOT=<v3_data_root>`
  - `TRINETRA_LAB_ROOT=<lab_root>`
  - `TRINETRA_RESEARCH_ROOT=<research_root>`
