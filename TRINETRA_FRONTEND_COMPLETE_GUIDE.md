# TRINETRA — Complete Frontend Modules & UX Guide (Phase 5.4)

**Frontend Stack:** React `18.3.1`, Vite `6.4.3` (`1,618` transformed modules), Tailwind CSS `3.4.17`, Lucide Icons `0.475.0`, Axios `1.7.9`  
**Theme & Shell (`AppShell.jsx`, `navigation.js`):** Light operational SOC palette (`rgb(248, 250, 252)` / `#ffffff` cards, `0px` horizontal overflow across `7` verified viewports), **5 locked navigation groups / 18 modules**, global `Ctrl+K` Command Palette, Notification Drawer, `SAFE_MODE ACTIVE` badge, and top-bar **Operator Unlock Modal** + `API / WS` connection indicator (using Phase 5.3 single-use `ws_ticket`).  
**Phase 5.3 Verified QA (`TRINETRA_DEMO_VALIDATION_RESULTS.json`):** `18/18` modules rendered cleanly, `0` error banners, `0` console errors, `0` page errors, `0` HTTP `>=500` errors, `ws_connected_under_local_auth_token = true`, `ws_403_errors_observed = []`.

---

## Navigation Overview (`5` Groups, `18` Modules)

| Group | Module ID | Sidebar Label | Primary Backend API Connections | Verified Status |
| :--- | :--- | :--- | :--- | :--- |
| **1. COMMAND CENTRE** | `soc_overview` | SOC Overview | `/api/v1/dashboard/overview`, `/api/v1/monitor/status`, `/api/v1/approvals/pending` | `2933` chars, Clean |
| | `network_monitoring` | Network Monitoring | `/api/v1/dashboard/traffic` | `974` chars, Clean |
| | `network_topology` | Network Topology | `/api/v1/dashboard/topology` | `3504` chars, Clean |
| | `traffic_replay` | Traffic Replay Studio | `/api/v1/dashboard/datasets`, `/api/v1/monitor/{status,start,stop,pause,resume}` | `1132` chars, Clean |
| **2. AI INTELLIGENCE** | `world_model` | World Model | `/api/v1/dashboard/world-model{,/probe,/shadow}`, `/api/v1/predict/*`, `/api/v1/research/predictive-validation` | `1962` chars (`8/8` tabs) |
| | `threat_intelligence` | Threat Intelligence | `/api/v1/correlation/{analyze,cases,health,iocs}`, `/api/v1/research/{events,warnings,ablations}` | `654` chars, Clean |
| | `host_intelligence` | Host Intelligence | `/api/v1/dashboard/hosts`, `/api/v1/netflow/{status,analyze}` | `3377` chars, Clean |
| **3. CYBERHEAL** | `incident_management` | Incident Management | `/api/v1/incidents/{filter,{id}/dossier,{id}/report,{id}/rollback}`, `/api/v1/rlm/records/*` | `2336` chars (`11/11` tabs) |
| | `agent_command_centre` | AI Agent Command Centre | `/api/v1/dashboard/agents`, `/api/v1/dashboard/agent-executions` | `4268` chars, Clean |
| | `guardian_safety` | Guardian & Safety | `/api/v1/dashboard/guardian`, `/api/v1/audit/verify` | `4400` chars, Clean |
| | `human_approvals` | Human Approvals | `/api/v1/dashboard/approvals`, `/api/v1/approvals/{id}/{approve,reject,cancel,execute}` | `2564` chars, Clean |
| | `response_verification` | Response & Verification | `/api/v1/dashboard/simulations`, `/api/v1/incidents/{id}/rollback` | `4169` chars, Clean |
| **4. ANALYTICS** | `analytics_research` | Analytics & Research | `/api/v1/dashboard/analytics`, `/api/v1/research/predictive-validation` | `3556` chars, Clean |
| | `security_events` | Security Event Explorer | `/api/v1/dashboard/events` | `16075` chars, Clean |
| | `reports_audit` | Reports & Audit | `/api/v1/dashboard/reports{,/download}`, `/api/v1/audit/verify` | `3134` chars, Clean |
| **5. SYSTEM** | `notifications` | Notifications | `/api/v1/dashboard/notifications{,/read-all,{id}/read}` | `6459` chars, Clean |
| | `system_health` | System Health | `/health`, `/api/v1/dashboard/system-health`, `/api/v1/netflow/status` | `1895` chars, Clean |
| | `settings` | Settings | Client `SettingsContext` (`localStorage`, auto-refresh, density) | `1013` chars, Clean |

---

## Detailed Module Reference (`1–18`) with Verified Light-Theme Screenshots

### 1. SOC Overview (`SocOverviewPage.jsx`)
- **Purpose & Data Source:** High-level executive security posture powered directly by live SQLite & streaming counters (`/api/v1/dashboard/overview`).
- **Features & Interactions:** Displays KPI summary cards (Active Incidents, Pending Approvals, Guarded/Protected Blocks, World Model State Health), multi-horizon risk trajectory panel, recent incidents quick jump, and active approvals queue.

![SOC Overview](docs/assets/screenshots/01_soc_overview.png)

### 2. Network Monitoring (`NetworkMonitoringPage.jsx`)
- **Purpose & Data Source:** Real-time/replayed bidirectional flow telemetry (`/api/v1/dashboard/traffic`, WebSocket auto-refresh).
- **Features & Interactions:** Protocol breakdown charts (`TCP`, `UDP`, `ICMP`, `Other`), live traffic volume timeline, filterable flow inspector table, and CSV export.

![Network Monitoring](docs/assets/screenshots/02_network_monitoring.png)

### 3. Network Topology (`NetworkTopologyPage.jsx`)
- **Purpose & Data Source:** Interactive SVG host-communication graph aggregated from `AssetContextStore`, active incidents, and observed flow peers (`/api/v1/dashboard/topology`).
- **Features & Interactions:** Interactive zoom, pan, node selection displaying risk/criticality metadata, and direct cross-navigation into Host Intelligence or Incident Management.

![Network Topology](docs/assets/screenshots/03_network_topology.png)

### 4. Traffic Replay Studio (`TrafficReplayStudioPage.jsx`)
- **Purpose & Data Source:** Deterministic offline PCAP/dataset playback control (`/api/v1/dashboard/datasets`, `/api/v1/monitor/*`).
- **Features & Interactions:** Select verified local captures (`synthetic_trace.pcap`, `test_trace.pcap`), validate compatibility, Start / Pause / Resume / Stop replay streams, and inspect rolling packet/flow counters cleanly separated as `REPLAY` provenance.

![Traffic Replay Studio](docs/assets/screenshots/04_traffic_replay.png)

### 5. World Model (`WorldModelPage.jsx`)
- **Purpose & Data Source:** Neural state forecasting observatory backed by `best_model.pt`, detached Candidate C telemetry (`/api/v1/dashboard/world-model{,/probe,/shadow}`), `/api/v1/predict/*`, and Phase 4.3 research (`/api/v1/research/predictive-validation`).
- **Features & Interactions:** Switch prediction horizon (`k=1, 3, 5`), probe latest telemetry or upload CSV/PCAP, filter all `280` schema dimensions by 5 canonical groups, and navigate **8 verified sub-tabs** (`Overview`, `State Explorer`, `Forecast Explorer`, `Model Comparison`, `Feature Analysis`, `Shadow Evaluation`, `Model Governance`, `Pre-Onset Validation (P4.3)`). Explicitly warns that Candidate C stays `SHADOW ONLY / NOT PROMOTED`.

![World Model Overview](docs/assets/screenshots/05_world_model.png)

![World Model Pre-Onset Validation P4.3](docs/assets/screenshots/19_wm_pre_onset_tab.png)

### 6. Threat Intelligence (`ThreatIntelligencePage.jsx`)
- **Purpose & Data Source:** 6-signal correlation workbench & local IOC/Asset stores (`/api/v1/correlation/*`, `/api/v1/research/*`).
- **Features & Interactions:** Inspect signal registry (`SIGNAL_A..F`), run on-demand observable analysis (`/api/v1/correlation/analyze`), explore active cases and offline IOCs with explicit TTL freshness badges.

![Threat Intelligence](docs/assets/screenshots/06_threat_intelligence.png)

### 7. Host Intelligence (`HostIntelligencePage.jsx`)
- **Purpose & Data Source:** Unified per-host risk & communication profiles plus isolated Native NetFlow analyzer (`/api/v1/dashboard/hosts`, `/api/v1/netflow/status`, `/api/v1/netflow/analyze`).
- **Features & Interactions:** Search monitored IPs, view criticality/incident counts, run authorized CTU-13 Argus scenario scans while displaying `world_model_280d_compatible = False` boundary.

![Host Intelligence](docs/assets/screenshots/07_host_intelligence.png)

### 8. Incident Management (`IncidentManagementPage.jsx`)
- **Purpose & Data Source:** Transactional SQLite incident queue & complete 11-tab forensic dossier (`/api/v1/incidents/filter`, `/{id}/dossier`, `/{id}/report`, `/{id}/rollback`, `/api/v1/rlm/records/*`).
- **Features & Interactions:** Status/severity search filtering, row selection opening the **11-tab dossier drawer** (`Overview & Reports`, `Agent Timeline`, `Evidence & Provenance`, `Root Cause Hypotheses`, `Response Proposal`, `Guardian & Blast Radius`, `Human Approvals`, `Simulation Execution`, `Verification & Rollback`, `Reflective Learning`, `Audit & Hash Chain`), plus one-click `JSON`, `CSV`, `MD`, and `PDF` exports (all verified `HTTP 200`).

![Incident Management](docs/assets/screenshots/08_incident_management.png)

![Incident 11-Tab Dossier Drawer](docs/assets/screenshots/20_incident_dossier_drawer.png)

### 9. AI Agent Command Centre (`AgentCommandCentrePage.jsx`)
- **Purpose & Data Source:** Live architecture explorer for CyberHeal's `15` classes & deterministic workflow (`/api/v1/dashboard/agents`, `/api/v1/dashboard/agent-executions`).
- **Features & Interactions:** Inspect each agent node (`12` UI cards representing all `11` LangGraph nodes + `CommanderAgent`/orchestration), real SQLite step timings (`1,722` persisted `agent_executions`), and clear documentation noting deterministic rule logic vs ML World Models.

![AI Agent Command Centre](docs/assets/screenshots/09_agent_command_centre.png)

### 10. Guardian & Safety (`GuardianSafetyPage.jsx`)
- **Purpose & Data Source:** Non-bypassable safety policy rulebook and enforcement telemetry (`/api/v1/dashboard/guardian`, `/api/v1/audit/verify`).
- **Features & Interactions:** Browse active safety policies (`POL-*` / `G-01..G-18`), registered critical assets (`10.0.0.10`, gateways), blast-radius audits, and `PROTECTED_ASSET` / `BLOCKED_BY_GUARDIAN` veto history (`174` DB records).

![Guardian & Safety](docs/assets/screenshots/10_guardian_safety.png)

### 11. Human Approvals (`HumanApprovalsPage.jsx`)
- **Purpose & Data Source:** Cryptographic `plan_hash` human authorization console (`/api/v1/dashboard/approvals`, `/api/v1/approvals/{id}/{approve,reject,execute,cancel}`).
- **Features & Interactions:** Review proposed least-disruptive action (`SAFE_MODE=True` simulation-only gate), submit operator decision (requires Session Unlock / `X-TRINETRA-Token`), and observe tamper (`409`) or expiry (`410`) protections.

![Human Approvals](docs/assets/screenshots/11_human_approvals.png)

### 12. Response & Verification (`ResponseVerificationPage.jsx`)
- **Purpose & Data Source:** Isolated remediation simulation log and TRR verification console (`/api/v1/dashboard/simulations`, `/api/v1/incidents/{id}/rollback`).
- **Features & Interactions:** Filter verified vs rolled-back simulations, compare `state_before` vs `state_after` virtual state, confirm `real_os_mutated: false` provenance badges (`SAFE_MODE`), and initiate simulated rollback.

![Response & Verification](docs/assets/screenshots/12_response_verification.png)

### 13. Analytics & Research (`AnalyticsResearchPage.jsx`)
- **Purpose & Data Source:** Read-only empirical research metrics (`Phase 3.4.2`, `4.1`, `4.3`, `13`, `2.9`) from persisted CSV/JSON artifacts (`/api/v1/dashboard/analytics`, `/api/v1/research/predictive-validation`).
- **Features & Interactions:** Inspect World Model benchmark charts, detection metrics (`26` P3.4.2 rows), export CSVs, and view mandatory methodology limitations notice (`Candidate C UNPROMOTED`, `TTD < 0 NOT ESTABLISHED`).

![Analytics & Research](docs/assets/screenshots/13_analytics_research.png)

### 14. Security Event Explorer (`SecurityEventExplorerPage.jsx`)
- **Purpose & Data Source:** Unified searchable stream of SQLite `audit_events`, replay telemetry, local Omium JSON traces, and `blockchain.json` hash ledger (`/api/v1/dashboard/events`).
- **Features & Interactions:** Filter by source/severity and inspect raw structured event payloads (`16,075` rendered chars in QA check).

![Security Event Explorer](docs/assets/screenshots/14_security_events.png)

### 15. Reports & Audit (`ReportsAuditPage.jsx`)
- **Purpose & Data Source:** Exportable system reports and live SHA-256 chain verifier (`/api/v1/dashboard/reports`, `/download`, `/api/v1/audit/verify`).
- **Features & Interactions:** Trigger real-time `verify_audit_chain()` checks (`801` events valid) and download persisted validation, Threat Intel, World Model, and Guardian reports cleanly in `JSON`, `CSV`, `MD`, or `PDF`.

![Reports & Audit](docs/assets/screenshots/15_reports_audit.png)

### 16. Notifications (`NotificationsPage.jsx`)
- **Purpose & Data Source:** Backend-derived alert queue synchronized with header `NotificationDrawer` (`/api/v1/dashboard/notifications`).
- **Features & Interactions:** Mark individual/all notifications read (`POST .../read`) and jump directly to linked incidents or approvals.

![Notifications](docs/assets/screenshots/16_notifications.png)

### 17. System Health (`SystemHealthPage.jsx`)
- **Purpose & Data Source:** Deep diagnostic telemetry for API readiness, WebSocket client pool, checkpoint SHA-256 verification status, dataset availability, and Native NetFlow boundary (`/health`, `/api/v1/dashboard/system-health`, `/api/v1/netflow/status`).
- **Features & Interactions:** Inspect real-time service heartbeats, global token enforcement badges, and database WAL health (`DB_OK`).

![System Health](docs/assets/screenshots/17_system_health.png)

### 18. Settings (`SettingsPage.jsx`)
- **Purpose & Data Source:** Browser-local workspace preferences (`SettingsContext`) + read-only runtime guardrail inspector.
- **Features & Interactions:** Adjust polling interval (`autoRefreshSeconds`), table density, sidebar collapse, notification toggles, and confirm immutable `SAFE_MODE=True` offline posture.

![Settings](docs/assets/screenshots/18_settings.png)
