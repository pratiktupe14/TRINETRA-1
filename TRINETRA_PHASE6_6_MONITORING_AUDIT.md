# TRINETRA — Phase 6.6 Live Monitoring Architecture Audit

**Phase:** 6.6 — Controlled Live Network Monitoring, Real-Time Shadow Intelligence & Operational SOC Validation  
**Audit Scope:** `src/shield_rca/streaming/`, `src/shield_rca/telemetry/`, `src/shield_rca/network_state/`, `src/shield_rca/world_model/shadow_intelligence_service.py`, `configs/api/`, and `src/pages/`.

---

## 1. Existing Component Reuse & Pre-Implementation Audit Findings

| Component | File(s) Audited | Pre-6.6 Gap Identified | Phase 6.6 Resolution |
|---|---|---|---|
| **Live Capture Authorization** | `configs/api/monitor_routes.py`, `live_monitoring_service.py` | `LIVE_INTERFACE` could be attempted without explicit owner/scope/duration/privacy confirmation or operator RBAC check | Added `LiveCaptureAuthorization` & `LiveAuthorizationGate` in `live_capture_governance.py`; enforced on `/api/v1/monitor/live/authorize` and `LIVE_INTERFACE /start`. |
| **Capture Adapters & OS Readiness** | `src/shield_rca/streaming/capture_adapter.py` | `ScapyLiveCaptureAdapter` limited to `allowed_versions=(4,)`, defaulted BPF `"ip"`, lacked Windows Npcap/L3 diagnostics and explicit `UNSUPPORTED` state; raw Scapy enumerated 48 logical filters | Added `probe_capture_readiness()`, `get_available_interfaces_detailed()` (`psutil` + `scapy`), IPv4+IPv6 (`(4, 6)` / `"ip or ip6"`), `STARTING`/`UNSUPPORTED`/`DEGRADED`/`FAILED` states, and `FixturePacketInjectionAdapter`. |
| **Timestamp Disorder & Duplicates** | `telemetry/flow_aggregator.py`, `realtime_flow_aggregator.py` | Out-of-order timestamps pushed `flow_end_time` backwards; duplicates and termination reasons were unrecorded | Updated `FlowRecord.add_packet()` to clamp `min/max` timestamps & count `disordered_packets`; added bounded duplicate LRU detection, `flow_direction`, `termination_status`, `ipv4_flows`/`ipv6_flows`, and `payload_stripped=True`. |
| **Live Shadow Hook & Compatibility** | `live_monitoring_service.py`, `shadow_intelligence_service.py` | Shadow hook ran strictly on `CaptureMode.PCAP_REPLAY`; no `live_280d` domain guard to disable wall-clock hazards | Extended detached observer to authorized `LIVE_INTERFACE` (`domain="live_280d"`), strictly disabling `hazard_30s..300s` (`UNSUPPORTED_LIVE_DOMAIN_NO_WALLCLOCK_TRAINING`). |
| **Resource Thresholds** | `shadow_intelligence_service.py`, `live_monitoring_service.py` | Only runtime `0.40 GB` RAM threshold existed; allowed startup under low RAM | Separated `evaluate_resource_gate("startup")` (`1.00 GB` RAM / `2.00 GB` disk) from runtime (`0.40 GB` RAM) + memory-aware LRU trimming (`<0.65 GB`). |
| **WS Reliability & RBAC** | `configs/api/security.py`, `monitor_routes.py`, `src/App.jsx` | Missing `session_id`, monotonic `seq`, `WS_HEARTBEAT`, and role separation on sensitive live capture endpoints | Added `verify_role()`, `seq`/`session_id`, 15s `WS_HEARTBEAT`, 60 msg/s client cap, and frontend `event_id` deduplication. |
| **Frontend Modules** | `NetworkMonitoringPage.jsx`, `NetworkTopologyPage.jsx`, `SecurityEventExplorerPage.jsx` | Missing readiness/auth controls, capture stats/directions/latency, topology `first_seen`/`last_seen` & non-inference notice, and `LIVE_SHADOW_OBSERVATION` filter | Upgraded all 3 pages + shared `ShadowIntelligencePanels.jsx` while preserving all 18 sidebar modules and crisp light theme. |
