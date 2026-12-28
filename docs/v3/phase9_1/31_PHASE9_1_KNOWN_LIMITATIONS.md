# 31 — Phase 9.1 Known Limitations
1. **NVD Annual Coverage:** `2/25` annual files processed (`2003`, `2024`) plus full `modified` feed. The remaining `23/25` annual files are honestly labeled `NOT_PROCESSED`.
2. **OSV & Vulnrichment Samples:** `OSV PyPI` (`2,000`), `OSV npm` (`2,000`), and `Vulnrichment` (`2,000`) are bounded samples — not full archives.
3. **Single EPSS Snapshot:** One dated snapshot (`2026-12-28T12:00:19Z`, `435,181` CVEs); historical trend curves are intentionally omitted.
4. **PostgreSQL Unconfigured:** Operational v3 advisory DB runs locally on SQLite (`trinetra_vuln_v3.sqlite`).
5. **Advisory Scope Only:** No automatic patching, no active network scanning, no exploitation, no ML model training/promotion, `HOST_DISABLED`, `DESIGN_ONLY_DISABLED`.
6. **Playwright Sweep Scope:** Verified all `12/12` new `VULNERABILITY INTELLIGENCE` pages; legacy `99` pages were not re-swept in full.
