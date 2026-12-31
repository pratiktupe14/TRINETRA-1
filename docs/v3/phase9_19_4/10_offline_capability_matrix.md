# Phase 9.19.4 — 10 Offline Capability Matrix

## External URL Audit (Frontend Source & Built `dist/`)
- **Google Fonts removed** from `index.html` (`https://fonts.googleapis.com` and `https://fonts.gstatic.com` removed; local system font stack used in `src/index.css`).
- **Built `dist/index.html`:** `0` external URLs, `0` Google Fonts, `0` remote CDN links.
- **Built `dist/` JS/CSS/JSON:** Only W3C XML namespace literal `http://www.w3.org/XML/1998/namespace` inside `react_vendor` (never fetched).
- **Remaining source-only inert placeholder:** `https://dummy-soc.supabase.co` in `src/supabaseClient.js` (not invoked when unconfigured) and `https://example.invalid/test` in `TiIndicatorIntelPage.jsx`.

## Feature-by-Feature Offline Classification
| Feature / Capability | Classification | Notes |
|---|---|---|
| Command Centre | `FULLY_OFFLINE` | Static local UI + loopback FastAPI state |
| Incident management | `FULLY_OFFLINE` | Isolated SQLite WAL (`cyberheal_desktop.db`) |
| Local evidence review | `FULLY_OFFLINE` | Hash-linked local audit & evidence tables |
| Threat intelligence local search | `OFFLINE_WITH_LOCAL_DATA` | Requires local dataset root if querying processed intel |
| Vulnerability database local search | `OFFLINE_WITH_LOCAL_DATA` | Requires local NVD/advisory dataset root |
| Dataset registry | `OFFLINE_WITH_LOCAL_DATA` | Lists `UNCONFIGURED` cleanly without datasets |
| Detection rule catalog | `OFFLINE_WITH_LOCAL_DATA` | Sigma/YARA libraries bundled (`pySigma`, `yara-python`); rule archives external |
| Authorized offline replay | `OFFLINE_WITH_LOCAL_DATA` | Operates on approved local PCAP/CSV fixtures |
| Network data analysis | `OFFLINE_WITH_LOCAL_DATA` | `scapy` excluded from Core (GPL-2.0-only); passive replay via local files |
| System intelligence | `FULLY_OFFLINE` | Read-only local `psutil` / host diagnostics |
| Identity dataset analysis | `OFFLINE_WITH_LOCAL_DATA` | Operates on local Parquet/SQLite datasets |
| Digital Twin | `FULLY_OFFLINE` | Local topology & evidence-backed simulation |
| CyberHeal advisory | `FULLY_OFFLINE` | Deterministic offline multi-agent advisory (`SAFE_MODE=True`) |
| Guardian review | `FULLY_OFFLINE` | Local 18-check safety policy engine |
| Controlled fixture recovery | `FULLY_OFFLINE` | Benign local disposable fixtures only (`HOST_DISABLED`) |
| Universal Viewer | `FULLY_OFFLINE` | 11 output formats (`csv..yaml`, `ods` = `DEPENDENCY_MISSING`) |
| File conversion | `FULLY_OFFLINE` | PyArrow, openpyxl, ReportLab, PyYAML bundled |
| Report generation | `FULLY_OFFLINE` | Local HTML/PDF/MD/CSV/JSON exports |
| Model registry | `OFFLINE_WITH_LOCAL_DATA` | 68 registered entries on dev host; empty/metadata when pack absent |
| AI inference (optional pack) | `OFFLINE_WITH_MODEL_PACK` | Returns `MODEL_PACK_UNAVAILABLE` until authorized `TRINETRA-AI-Pack` registered |
| Supabase cloud mirror | `ONLINE_OPTIONAL` | Disabled by default; never required offline |
| Live packet capture (Npcap) | `DEPENDENCY_MISSING` | Npcap + `scapy` intentionally excluded from Core preview |
| ODS spreadsheet export | `DEPENDENCY_MISSING` | `odfpy` not bundled |
