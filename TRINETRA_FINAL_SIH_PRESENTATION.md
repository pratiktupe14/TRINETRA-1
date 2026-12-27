# TRINETRA — Final SIH26153 Presentation Deck Outline (18 Slides)

**Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**System:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Audience:** Smart India Hackathon Jury & Technical Evaluation Panel  

---

## Slide 1: Title & Problem Statement
- **Title:** *TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System*
- **Problem Code:** **SIH26153** — AI-Based Network Attack Forecasting from Network Traffic Data.
- **Core Tagline:** *Forecasting multi-horizon network state dynamics with non-bypassable CyberHeal safety governance (`SAFE_MODE=True`).*

## Slide 2: Problem Understanding
- Reactive SOC tools alert *after* floods, brute-force lockouts, or C2 sessions impact hosts.
- Key gap: predicting how aggregate network behavior evolves over upcoming windows ($k=1, 3, 5$ / $H=300s$), attributing which telemetry groups drive drift, and deciding *when* to escalate safely without crippling critical infrastructure.

## Slide 3: Limitations of Current Security Systems
1. **Post-onset detection lag** in signature IDS/SIEM pipelines.
2. **Dataset leakage & unrealistic claims** (memorized IPs, timestamp bugs, synthetic inflation).
3. **Unchecked automation danger** (blocking critical Domain Controllers/gateways due to false positives).
4. **Silent schema mismatches** when mixing flow formats (CICFlowMeter CSV vs Argus NetFlow).

## Slide 4: Proposed Solution — TRINETRA
- Four-tier offline-capable architecture:
  1. **Streaming & Replay Telemetry Engine** (`PCAP`, `CICFlowMeter CSV`, isolated `CTU-13 NetFlow`).
  2. **280-D Continuous World Model Engine** + isolated **Candidate C Shadow Pipeline**.
  3. **Predictive Trigger Gate & 6-Signal Correlator** (`ActionSafety`, `AttackStageMapper`, `State Delta XAI`).
  4. **CyberHeal 15-Class Multi-Agent Response** with **18-Check Guardian**, SHA-256 `plan_hash` Human Gate, `SafeSimulationEnvironment`, TRR Verification, and SHA-256 Audit Chain.

## Slide 5: Innovation & Uniqueness
- **Group-Gated Residual State Dynamics (`TemporalContextResidualModel`):** Disentangles 5 canonical behavioral subspaces (`150 + 48 + 66 + 6 + 10 = 280-D`, zero IP/MAC leakage).
- **Honest XAI & Non-Fabrication:** Exact **State Delta Attribution** (`NOT SHAP`); never guesses MITRE IDs or host-internal `EXPLOITATION`/`Persistence` from passive flows alone.
- **Governed Shadow Promotion Gate:** First system to couple neural forecasting directly with formal promotion blocks (`G1–G7`) — Candidate C stays `UNPROMOTED` despite `+19.85%` Z-MAE improvement because Botnet ROC-AUC (`0.5604`) is `< 0.70`.
- **Tamper-Resistant `SAFE_MODE=True` Control Plane:** Non-bypassable 18-check Guardian + single-use WS ticket + atomic SQLite CAS + `HTTP 410` expiry + crash auto-recovery.

## Slide 6: Technical Architecture
- Embed diagram / walkthrough of the 3 decoupled planes, `95` FastAPI HTTP method-path pairs (`94` paths) + `1` WebSocket (`/api/v1/monitor/ws`), WAL SQLite `v2` (`11` domain tables + `schema_migrations` + internal `sqlite_sequence` = `13` tables), and `React 18 / Vite 6.4.3` UI (`1,618` modules).
- Emphasize single-host offline portability (`127.0.0.1`, `TRINETRA_LOCAL_AUTH_TOKEN`, `TRINETRA_OFFLINE_ONLY=true`).

## Slide 7: World Model Intelligence (`78-D -> 280-D`)
- Show `CANONICAL_FEATURES` (`78-D`) -> `5` state groups (`280-D`) -> `TimeHorizonConditioner` ($\hat{S}_{t+k} = S_t + \Delta\hat{S}$).
- Contrast Active Synthetic-Trained `StateResidualDynamicsModel` (`best_model.pt`, `143,816` params) vs Shadow `TemporalContextResidualModel` (`Candidate C`, `195,912` params) vs GRU (`291,912`) vs GRU-Attention (`324,936`) vs Ridge (`79,240`) vs Persistence (`0`).
- Embed [fig1_world_model_comparison.png](docs/assets/charts/fig1_world_model_comparison.png).

## Slide 8: CyberHeal Multi-Agent System (`15` Classes)
- Walkthrough of **11** deterministic `ShieldLangGraph` `BaseAgent` nodes (`Intake`, `Sentinel`, `ThreatIntel`, `Causor`, `Planner`, `Guardian`, `Executor`, `Verifier`, `Escalation`, `ReflectiveLearning`, `Scribe`) + **4** orchestrator/helper classes (`CommanderAgent`, `DiagnosisAgent`, `ApprovalGate`, `FinalStatusAgent`).
- Clearly contrast statistical ML (World Model / Logistic / HistGBM) from deterministic workflow agents and offline rule-based RLM (`RLM_AUTONOMOUS_MUTATION_FORBIDDEN = True`).

## Slide 9: Dataset & Training Methodology (`39.04M` Flows)
- Present verified volumes: **CIC-IDS2017** (`2,830,743` raw / `2,830,628` usable), **CSE-CIC-IDS2018** (`16,233,002` raw, 12h rollover repaired), and **CTU-13** (`19,976,700` raw, isolated `14->31->65-D`).
- Highlight anti-leakage controls: chronological splits (`493,539` train / `105,627` val / `105,645` test pairs), `(T-1)+k_max` buffers, `t_avail = t_start + max(dur,0)`, zero IP columns, and `100x` permutation negative controls (`0.476–0.506`).

## Slide 10: Complete End-to-End Working Workflow
- Trace `PCAP/CSV -> 78-D -> 280-D -> Best/Shadow WM -> Risk/Stage/Delta -> TriggerGate -> Commander -> Guardian -> Approval -> SafeSimulation -> TRR Verifier -> Offline RLM -> Audit Chain -> 18-Module UI`.
- Highlight Phase 5.3 fixes (`ws_ticket`, `HTTP 410`, `ActionSafety.GUARDED`, `INTERRUPTED_BY_RESTART` auto-reconnect).

## Slide 11: Frontend Demonstration (`18/18` Light-Theme Modules)
- Showcase crisp light-theme UI (`rgb(248, 250, 252)`), `5` nav groups, `8/8` World Model tabs, `11/11` Incident Dossier tabs, `JSON/CSV/MD/PDF` exports, `Ctrl+K` Command Palette, and Operator Unlock flow.
- Show [01_soc_overview.png](docs/assets/screenshots/01_soc_overview.png) & [05_world_model.png](docs/assets/screenshots/05_world_model.png).

## Slide 12: Scientific Evaluation & Honest Results
- Embed [fig2_cross_dataset_and_pre_onset.png](docs/assets/charts/fig2_cross_dataset_and_pre_onset.png) & [fig3_pre_onset_roc_and_negative_controls.png](docs/assets/charts/fig3_pre_onset_roc_and_negative_controls.png).
- Show measured gains (`+19.85%` Z-MAE vs Prod; `CSE-2018 Known H=300s` `3/7` median `120s` lead time; `CTU-13` `11/21` Known `150–180s`) **alongside honest misses** (`0/5` unseen CSE-2018, `0/3` unseen CTU-13, `30sBins` `-3.04%`).

## Slide 13: Safety, Governance & Responsible AI
- 18-Check Non-Bypassable `GuardianSafetyEngine v4.2.0` (`PROTECTED_ASSET` critical blocks, `0` simulations).
- Cryptographic SHA-256 `plan_hash`, `ActionSafety.GUARDED`, atomic SQLite CAS, `HTTP 410` expiry, `SAFE_MODE=True` (`real_os_mutated=false`), immutable `audit_events` hash chain (`801` events), offline RLM review gate.

## Slide 14: Feasibility & Scalability
- Single-host CPU inference (`0.76 ms` Prod / `1.32 ms` Cand C P50 latency per state vector).
- Chunked memmap CSV ingestion handles `16.2M+` flow records cleanly within commodity RAM.
- SQLite WAL + indexed v2 schema + bounded WS (`32` clients / `200`-item queue) sustains offline multi-tab SOC operation.

## Slide 15: Impact & Value for SIH26153
- Replaces fragile "black-box auto-blocking" demos with a scientifically auditable research testbed.
- Gives SOC defenders explainable per-feature trajectory drivers, blast-radius safety gates, reversible simulation rehearsals, and forensic exports before touching live production networks.

## Slide 16: System & Scientific Limitations (Transparent Disclosure)
- Unscaled `best_model.pt` (`1.181e8` scaler divergence) yields low raw risk (`0.054–0.130`) on raw CIC-2017/2018 flows.
- Candidate C remains `UNPROMOTED` (`Botnet ROC-AUC 0.5604 < 0.70`, `30sBins` `-3.04%`).
- Unseen-attack advance warning ($TTD < 0$) not established (`0/5` CSE-2018, `0/3` CTU-13); split-conformal coverage drops `90.5% -> 73.3%` under shift.
- Offline demo only (`SAFE_MODE=True`, external datasets, no kernel `libpcap` driver installed locally).

## Slide 17: Future Roadmap (`P1–P6`)
- `P1`: Adaptive Conformal Inference (ACI) for shift resilience.
- `P2`: Cadence-invariant multi-scale models (`W=20` + `5s`/`15s`/`30s` bins).
- `P3`: Governed training & promotion of scale-aligned candidates passing all `G1–G7` gates.
- `P4–P6`: Entity-longitudinal `FW/hr` control, TLS/DNS + EDR fusion, optional Npcap shadow tap.

## Slide 18: Conclusion & Verification Summary
- **`READY WITH CONDITIONS`** for offline research demonstration: **`510 passed, 0 failed, 0 skipped`** (CTU-13 env) / **`507 passed, 3 conditional skips`** (default), `pip check` `0`, `1,618` Vite modules, `6/6` offline demos `PASSED`, `18/18` UI modules clean, live DB (`257` incidents) & all `4` checkpoints bit-identical.
