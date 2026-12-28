# 23 — Knowledge Freshness Report
Offline manual refresh only (`POST /api/v3/vulnerabilities/snapshots/refresh`, operator auth `401`). No background internet downloads.
- `CURRENT`: CISA KEV (`1,867`), FIRST EPSS (`435,181`, `2026-12-28T12:00:19Z`), NVD Modified (`6,984`), MITRE CWE (`985`).
- `PARTIAL`: NVD 2024 & 2003 (`2/25` annual files), OSV PyPI (`2,000`), OSV npm (`2,000`), Vulnrichment (`2,000`), VEX Hub (`15,342` statements / `100` files).
- See [33_knowledge_refresh_and_recovery.svg](../diagrams/33_knowledge_refresh_and_recovery.svg).
