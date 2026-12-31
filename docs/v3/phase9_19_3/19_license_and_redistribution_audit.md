# License & Redistribution Audit

- Full inventory generated at `packaging/licenses/THIRD_PARTY_NOTICES.md`.
- **Exact copyleft / weak-copyleft packages discovered in `.venv` (`6`):**
  1. `scapy==2.8.0` — **`GPL-2.0-only`** (strong copyleft; **excluded** from Core PyInstaller spec)
  2. `psycopg==3.3.11` — **`LGPL-3.0-only`** (**excluded** from Core spec)
  3. `psycopg-binary==3.3.11` — **`LGPL-3.0-only`** (**excluded** from Core spec)
  4. `pySigma==1.5.1` — **`LGPL-2.1-only`** (review dynamic link/notice compliance)
  5. `certifi==2026.11.20` — **`MPL-2.0`** (include file-level notice)
  6. `orjson==3.13.0` — **`MPL-2.0 AND (Apache-2.0 OR MIT)`** (include notice)
- Raw datasets remain **excluded** pending upstream redistribution clearance. Classification: **`LICENSE_REVIEW_PENDING`**.
