# TRINETRA — Phase 6.5 Pre-Integration Architecture Audit

**Phase:** 6.5 — Controlled Shadow Intelligence Integration, Operational Intelligence APIs & Enterprise SOC Frontend Integration  
**Audit Scope:** Full read-only inspection of backend APIs, World Model pipeline, CyberHeal persistence/safety modules, streaming replay loop, and all 18 React modules (`SAFE_MODE=True`, all research models `UNPROMOTED`).

---

## 1. Reusable Backend Components & Integration Map

| Domain / Layer | Verified Existing File(s) | Reusable Symbols / Responsibilities | Phase 6.5 Reuse Strategy |
|---|---|---|---|
| **Production World Model** | `src/shield_rca/world_model/service.py`, `inference.py`, `checkpoint.py`, `trigger_gate.py` | `PredictiveService`, `predictive_service`, `PredictiveTriggerGate`, `load_world_model_checkpoint` | **Keep 100% invariant.** Never route shadow outputs into `PredictiveTriggerGate` or production predictions. |
| **World Model Governance & Legacy Shadow** | `src/shield_rca/world_model/registry.py`, `shadow_wrapper.py` | `ModelRegistry`, `RegisteredModelEntry`, `ShadowWorldModelWrapper`, `ShadowConfig` | Extend/complement via `ResearchModelRegistry` covering Production, Cand C, D1–D4, E1–E3, E2_ep1/comp, F1–F3 & statistical baselines. |
| **Phase 6.2–6.4 Research Models** | `src/shield_rca/world_model/candidate_d.py`, `candidate_e.py`, `candidate_f.py`, `probability_calibration.py`, `alert_policy.py`, `risk_intelligence.py` | `MultiScaleGroupGatedTCN`, `ForecastHazardFusionTCN`, `DomainAwarePredictiveWorldModel`, `EventAwareHazardTCN`, `CalibratedWeightedFusion`, `RiskStackingFusion`, `UncertaintyAwareMoE`, `AdvancedRiskIntelligenceEngine`, `AlertPolicyEngine` | **Reuse directly** inside isolated `ShadowIntelligenceService` with lazy loading, schema/domain guards, and CPU/GPU adaptive execution. |
| **Offline Replay Pipeline** | `src/shield_rca/streaming/live_monitoring_service.py` (`_process_network_state`) | `LiveMonitoringService`, `TemporalWindowEngine`, `RealtimeFlowAggregator` | Add **read-only detached copy observer** after `predictive_service.execute_from_state(...)` fires ONLY when explicit shadow mode is enabled and `PCAP_REPLAY` is active; wrap in isolated `try/except` so errors never touch production. |
| **CyberHeal Safety & Offline Simulation** | `src/shield_rca/cyberheal/guardian_engine.py`, `simulation_env.py`, `world_model/offline_cyberheal_sim.py`, `post_verification.py`, `safe_remediation.py` | `GuardianSafetyEngine`, `SafeSimulationEnvironment`, `OfflineCyberHealSimHarness`, `is_safe_mode_enforced()` | Reuse directly to expose verified isolated research-simulation workflows into Command Centre & Guardian UI without touching live `cyberheal.db`. |
| **Operational DB (Protected)** | `src/shield_rca/cyberheal_db.py`, `src/shield_rca/incident_approval_store.py` | `CyberHealDatabase`, `DEFAULT_DB_PATH` (`artifacts/incidents/cyberheal.db`) | **Never mutate from shadow path.** Create a dedicated isolated SQLite DB `artifacts/shadow_intelligence/shadow_telemetry.db`. |
| **FastAPI Security & Routes** | `configs/api/main.py`, `security.py`, `research_routes.py`, `dashboard_routes.py`, `monitor_routes.py` | `SecurityBoundaryMiddleware`, `is_sensitive_mutation_request`, `verify_sensitive_operator_token`, `issue_ws_ticket` | Register `/api/v1/shadow/` as sensitive mutation prefix in `security.py`; add dedicated `configs/api/shadow_routes.py` mounted cleanly in `main.py` alongside `research_routes.py` & `dashboard_routes.py`. |

---

## 2. Frontend 18-Module Integration Map (`src/App.jsx` & `src/pages/`)

All 18 sidebar navigation modules remain preserved in `src/config/navigation.js` and `src/App.jsx`:
1. `soc_overview` (`SocOverviewPage.jsx`) — **Update (Module A):** Add active intelligence services card, Production vs Shadow isolation status banner, research early warnings, model health, real inference latency, evidence quality, and live vs recorded replay badge.
2. `network_monitoring` (`NetworkMonitoringPage.jsx`) — Unchanged.
3. `network_topology` (`NetworkTopologyPage.jsx`) — Unchanged.
4. `traffic_replay` (`TrafficReplayStudioPage.jsx`) — **Update (Module D):** Integrate shadow enable/disable control, dataset/session selection (`CSE-18`, `CTU-13`, `CIC-17`, PCAP replay), observed vs predicted state delta chart, research threat timeline, lead-time summary.
5. `world_model` (`WorldModelPage.jsx`) — **Update (Module B):** Add Research Model Registry tab, Candidate F/E/D comparison, multi-horizon hazard `30s/60s/120s/300s`, uncertainty intervals, model disagreement, calibration error, and limitations panel.
6. `threat_intelligence` (`ThreatIntelligencePage.jsx`) — **Update (Module C):** Display calibrated research current vs future attack probabilities, horizons, abstention states, provenance, and strict anomaly-vs-probability separation.
7. `host_intelligence` (`HostIntelligencePage.jsx`) — Unchanged.
8. `incident_management` (`IncidentManagementPage.jsx`) — Unchanged (operational incident records isolated from shadow telemetry).
9. `agent_command_centre` (`AgentCommandCentrePage.jsx`) — **Update (Module F):** Integrate verified isolated simulation scenarios (`OfflineCyberHealSimHarness`) clearly badged `RESEARCH SIMULATION ONLY (SAFE_MODE=True)`.
10. `guardian_safety` (`GuardianSafetyPage.jsx`) — **Update (Module G):** Add Shadow Isolation status card, Emergency Shadow Shutdown button (authenticated), abstention reasons, model compatibility failures, and research non-authority notice.
11. `human_approvals` (`HumanApprovalsPage.jsx`) — Unchanged.
12. `response_verification` (`ResponseVerificationPage.jsx`) — Unchanged.
13. `analytics_research` (`AnalyticsResearchPage.jsx`) — **Update (Module E):** Integrate Phase 6.4/6.5 `F1–F3`, `E1–E3`, `D1–D4` ROC-AUC, PR-AUC, FPR, event recall, lead time, calibration ECE/Brier/NLL, Train vs Val vs Dev Benchmark vs Holdout distinctions, and Phase 6.4 scientific disclosures (`CIC-17` overlap, `CTU-13` Murlo lineage, `E1` anomaly proxy).
14. `security_events` (`SecurityEventExplorerPage.jsx`) — Unchanged.
15. `reports_audit` (`ReportsAuditPage.jsx`) — Unchanged.
16. `notifications` (`NotificationsPage.jsx`) — Unchanged.
17. `system_health` (`SystemHealthPage.jsx`) — **Update (Module H):** Display live Shadow Worker health, loaded model cache count, bounded queue depth, p50/p95/p99 latency, error counts, resource guard headroom, and GPU/CPU metrics.
18. `settings` (`SettingsPage.jsx`) — Unchanged.
