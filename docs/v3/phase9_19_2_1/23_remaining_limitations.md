# Remaining Scientific, Engineering & Environmental Limitations

- Single-pass `pytest -q` had `2` transient load/resource-guard failures (`809/811`; both pass `2/2` isolated).
- Post-fix Chromium verification covered `16` targeted routes (`0` console/page/HTTP errors); the full `340 × 7` (`2,380`) matrix was run immediately prior to the 2-line `ar_reconciliation` & 8-page `catch` fix.
- `WF09`/`WF11` live probe script used outdated paths (corrected in doc; live `/api/v3/vulnerabilities/overview` verified in router source).
- Page-level action buttons (`292` buttons) were not all individually clicked end-to-end inside Playwright.
- Manual screen-reader testing (NVDA/JAWS/VoiceOver) not performed.
- `ods` export remains `DEPENDENCY_MISSING` (`odf` not installed).
- External PostgreSQL, Redis, pgvector, and S3 remain `UNCONFIGURED`.
- `C:` free disk (`8.09 GB`) and host RAM (`1.57–2.34 GB` free) prevent GPU training / VM provisioning.
- Live guest VMs, physical-host remediation, and production model promotion remain disabled (`RESEARCH_ONLY`).
