# 23 — Known Limitations & Deferred Capabilities

1. **Bounded Samples on Multi-GB Archives:** `OSV PyPI`/`npm` (500 JSON each), `CISA Vulnrichment` (500 JSON), `FIRST EPSS` (5,000 rows), `VEX Hub` (100 files), and `NVD` (2003 annual feed) were processed as bounded representative samples due to low available RAM (`1.49 GB`) and tight `C:` free space (`2.46 GB`). Full multi-year NVD (2002–2026) and full OSV/AIOps/LANL conversions remain deferred.
2. **MITRE ATT&CK Enterprise Matrix:** ICS and Mobile matrices were normalized end-to-end; Enterprise matrix (`~55 MB` JSON) can run via the exact same `normalize_mitre_attack_stix()` adapter when RAM headroom allows.
3. **Optional Infrastructure:** PostgreSQL server remains unconfigured/not installed locally; Redis, pgvector, and S3-compatible off-device storage are future optional phases.
4. **Single-Worker Model:** Default concurrency is strictly `1` worker; distributed multi-worker queues are deferred.
5. **Advisory Scope Only:** No ML model training/promotion, no autonomous host remediation (`HOST_DISABLED`), Level 4 `DESIGN_ONLY_DISABLED`.
6. **Non-DE Pages Playwright Sweep:** Playwright verified all `12/12` `DATA ENGINEERING` pages (`8` existing/upgraded + `4` new) in this phase; full sweep of the remaining `87` legacy pages was kept bounded to preserve laptop RAM.
