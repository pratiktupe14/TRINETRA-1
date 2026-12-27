# TRINETRA v1.0 — Enterprise React SOC Console Guide (`18 Modules`)

**Frontend Stack:** React `18` + Vite `6` + Tailwind CSS (Enterprise Light Theme, background `#f8fafc`)  
**Production Bundle:** `npm run build` -> `dist/` (`1,619` modules transformed in `13.69s`, `0` errors)

---

## 1. Navigation Shell & Global Controls (`src/App.jsx`, `AppShell.jsx`)

- **Command Palette (`Ctrl+K`):** Cross-module instant jump to pages, hosts, and incidents.
- **Notification Drawer:** Real-time WebSocket (`wsConnected`) & polling status indicators (`SAFE_MODE=True` badge visible persistently).
- **Operator Auth Modal:** Prompts operator for local token (`POST /api/v1/auth/operator-verify`), storing only session memory / issuing single-use 30s `ws_ticket` (`0` embedded secrets in JS bundle).

---

## 2. All 18 Verified Console Modules

| # | Sidebar Module | Source Page (`src/pages/`) | Core Operational Purpose |
|---:|---|---|---|
| 1 | **SOC Overview** | `SocOverviewPage.jsx` | Global telemetry KPIs, active incidents, active monitor status, World Model risk snapshot |
| 2 | **Network Monitoring** | `NetworkMonitoringPage.jsx` | Authorized Wi-Fi Npcap passive capture start/stop, interface selection, live FPS/flow telemetry |
| 3 | **Network Topology** | `NetworkTopologyPage.jsx` | Passive host graph visualization (`73` observed nodes during live/replay validation) |
| 4 | **Traffic Replay Studio** | `TrafficReplayStudioPage.jsx` | PCAP (`synthetic_trace.pcap`), CIC CSV, and isolated Argus NetFlow replay launcher |
| 5 | **World Model** | `WorldModelPage.jsx` | `8` interactive tabs comparing frozen `best_model.pt` against Shadow Candidates (`C`–`G3`), OOD alerts, attribution |
| 6 | **Threat Intelligence** | `ThreatIntelligencePage.jsx` | Offline IOC hits (`ioc_store.py`) and 6-signal `MultiSignalCorrelationEngine` cases |
| 7 | **Host Intelligence** | `HostIntelligencePage.jsx` | `AssetContextStore` criticality ratings (`LOW`/`MEDIUM`/`HIGH`/`CRITICAL`), maintenance windows |
| 8 | **Incident Management** | `IncidentManagementPage.jsx` | `11`-tab full incident dossier (Evidence, Agents, Proposals, Guardian, Approval, Execution, Verification, RLM, Audit, JSON/CSV/MD/PDF Export) |
| 9 | **AI Agent Command Centre** | `AgentCommandCentrePage.jsx` | Live step-by-step CyberHeal LangGraph execution timeline with input/output references |
| 10 | **Guardian & Safety** | `GuardianSafetyPage.jsx` | Policy v4.2.0 19-check matrix, blast radius assessments, blocked/criticality violation log |
| 11 | **Human Approvals** | `HumanApprovalsPage.jsx` | Pending Cryptographic SHA-256 `plan_hash` approval, rejection, and revocation controls |
| 12 | **Response & Verification** | `ResponseVerificationPage.jsx` | Virtual control plane + `127.0.0.1` Lab TRR (`Threat Reduction Ratio`) & rollback ledger |
| 13 | **Analytics & Research** | `AnalyticsResearchPage.jsx` | Dataset audit metrics, conformal prediction intervals, and Candidate C–G model comparisons |
| 14 | **Security Event Explorer** | `SecurityEventExplorerPage.jsx` | Unified searchable stream of flow anomalies, trigger decisions, and correlation events |
| 15 | **Reports & Audit** | `ReportsAuditPage.jsx` | SHA-256 hash-linked audit verification (`chain_valid`) & sandboxed artifact report downloader |
| 16 | **Notifications** | `NotificationsPage.jsx` | Alert notifications queue with mark-read / navigate-to-incident actions |
| 17 | **System Health** | `SystemHealthPage.jsx` | Live Npcap readiness, RTX 3050 GPU VRAM / CPU %, SQLite v2 integrity, protected hash table |
| 18 | **Settings** | `SettingsPage.jsx` | Auto-refresh cadence (`5s`), notification preferences, operator session token dialog |
