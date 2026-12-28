# 35 — Phase 9.2 Known Limitations
1. **NVD Annual Coverage:** `3/25` annual files processed (`2003`, `2024`, `2025`) plus full `modified` feed (`92,043` unique CVEs across 2024+2025+modified). Remaining `22/25` marked `NOT_PROCESSED`.
2. **MalwareBazaar Sample:** `10,000`-row metadata sample only; zero malware samples stored or executed.
3. **Detection Rules:** `rules-master.zip` inspected as metadata only; incomplete `.crdownload` explicitly refused.
4. **No Neo4j / Redis / PostgreSQL Server:** Lightweight indexed SQLite (`trinetra_kg_v3.sqlite`) operational; centralized DBs remain optional/future.
5. **Advisory Only:** Zero active recon, zero auto-blocking/quarantine/patching, zero ML training, `HOST_DISABLED`, `DESIGN_ONLY_DISABLED`.
6. **Playwright Sweep Scope:** Verified all `12/12` new `THREAT INTELLIGENCE` pages; legacy `111` pages not re-swept in full.
