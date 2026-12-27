# TRINETRA — Final Complete Project Report (Phase 5.4)

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Current Baseline:** Phase 5.3 Verified (`READY WITH CONDITIONS` — Offline Research & SIH Demonstration Only)  
**Operational Posture:** `SAFE_MODE=True` | Candidate C: `UNPROMOTED (ISOLATED SHADOW ONLY)`  

---

## 1. Project Introduction & Problem Statement (SIH26153)

Modern Security Operations Centers (SOCs) predominantly operate **reactively**: signature-based intrusion detection systems (IDS/IPS) and SIEM correlation rules raise alerts *after* malicious flows or host compromises have already materialized. Even when anomaly detectors identify ongoing floods or brute-force attacks, analysts still face fragmented alert pipelines, unverified root-cause attribution, brittle automation scripts capable of disrupting critical infrastructure, and little transparency into multi-horizon traffic evolution.

**SIH26153** challenges teams to forecast network attack trajectories and anomalous state evolution directly from network traffic data (`PCAP`, flow records, and `NetFlow`), translate forecasts into interpretable risk and attack stages, and connect early threat indicators to safe, verifiable incident response.

**TRINETRA** addresses SIH26153 as an integrated offline cybersecurity research platform combining:
1. **Continuous Network State World Models** predicting future $k$-step (`k = 1, 3, 5`) transitions $\hat{S}_{t+k} = S_t + \Delta \hat{S}(S_t, k, \Delta\tau)$ in a leak-free, IP/MAC-free **280-dimensional** state space built from **78-dimensional** canonical flow features.
2. **Causal Multi-Signal & Stage/Trigger Gating (`PredictiveTriggerGate`)**, pairing World Model drift with Sentinel statistical anomalies, network behaviour, local threat intelligence, and asset context under strict non-fabrication guarantees (`AttackStageMapper` + `State Delta Attribution`, explicitly not SHAP).
3. **CyberHeal Multi-Agent Orchestration (`SAFE_MODE=True`)** featuring **15** implemented agent/orchestration classes (`11` deterministic LangGraph `BaseAgent` workflow nodes + `4` orchestrator/gate classes), governed by a non-bypassable **18-check `GuardianSafetyEngine` (`v4.2.0`)**, cryptographic SHA-256 `plan_hash` human authorization, an isolated in-memory **5-action simulation environment**, post-remediation **Threat Reduction Ratio (`TRR`) verification**, SHA-256 hash-linked SQLite audit chains, and offline-only Reflective Learning (`RLM_AUTONOMOUS_MUTATION_FORBIDDEN = True`).
4. **A 5-Group, 18-Module Light-Theme SOC React Dashboard** providing live replay control, World Model exploration, 11-tab incident dossiers, exportable reports (`JSON`, `CSV`, `MD`, `PDF`), and transparent scientific benchmarking.

---

## 2. Existing Cybersecurity Challenges Addressed

| Challenge | How TRINETRA Addresses It | Honest Evidence / Boundaries |
| :--- | :--- | :--- |
| **Post-hoc static alerting** | Forecasts $S_{t+k}$ trajectories across `k = 1, 3, 5` windows + `H=300s` pre-onset research pipelines | Partial pre-onset signal established on known families (`CSE-2018` `3/7` median `120s`), not reliable standalone on unseen attacks (`0/5` CSE-2018, `0/3` CTU-13). |
| **Dataset leakage & synthetic inflation** | Stripped IPs/MACs/hostnames in 280-D state, fixed `12h` daytime clock rollovers, causal `(T-1)+k_max` buffers, `100x` permutation controls | Negative controls collapse cleanly to chance (`ROC-AUC 0.476–0.506`). |
| **Unchecked model promotion risk** | `ModelRegistry` promotion gates (`G1–G7`) + `ShadowWorldModelWrapper` isolated execution | Candidate C beat Prod `+19.85%` in Z-MAE (`p_Holm = 0.0150`) yet stays **UNPROMOTED** after failing Botnet ROC-AUC (`0.5604 < 0.70`). |
| **Unsafe autonomous containment** | Mandatory `GuardianSafetyEngine` (18 checks), `ActionSafety.GUARDED`, human `plan_hash` approval, and in-memory simulation | `BLOCKED_BY_GUARDIAN` stops `CRITICAL` asset quarantine with `0` simulated actions; `real_os_mutated = false` in all checks. |
| **Inconsistent schemas across datasets** | Isolated Native Argus NetFlow (`14 -> 31 -> 65-D`) explicitly separated from `280-D` World Model (`world_model_280d_compatible = False`) | Prevents silent feature misalignment between CICFlowMeter and Argus `.binetflow`. |

---

## 3. Objectives, Innovation & Uniqueness

### Core Objectives
1. Deterministic transformation of heterogeneous traffic (`PCAP`, `CICFlowMeter CSV`, offline `Argus NetFlow`) into leakage-free behavioral vectors.
2. Multi-horizon state forecasting with rigorous cross-dataset and statistical benchmarking against persistence, ridge linear dynamics, logistic regression, and histogram gradient-boosted trees (`HistGBM`).
3. Fail-closed CyberHeal autonomous triage + human-gated simulated remediation persisted in a normalized transactional SQLite (`v2`, WAL mode) store.
4. Full offline portability for authorized Windows demonstration (`START_TRINETRA.bat` / `STOP_TRINETRA.bat`, `TRINETRA_OFFLINE_ONLY=true`).

### Key Architectural Innovations
- **Residual Group-Gated Continuous State Forecasting (`TemporalContextResidualModel`):** Disentangles the asymmetric `280-D` state into `5` semantic groups (`150` continuous + `48` TCP flags + `66` shape + `6` endpoint structural + `10` macro) before gated fusion.
- **Explicit Separation of Passive Flow Observability & Host Intrusion:** Maps passive network drift only to observable stages (`RECONNAISSANCE`, `INITIAL_ACCESS`, `INFILTRATION`, `IMPACT`) while mapping unobservable host-internal stages (`EXPLOITATION`, `Execution`, `Persistence`, `Privilege Escalation`) to `UNKNOWN`, prohibiting fabrication of unverified MITRE ATT&CK IDs.
- **Decoupled Operational & Shadow Research Planes:** Live telemetry feeds `best_model.pt`, while `Candidate C` runs strictly in detached shadow mode, governed by automated promotion gates.
- **Crash-Resilient Deterministic Orchestration with Non-Bypassable Guardian Veto:** Combines per-approval async locks, atomic SQLite Compare-And-Swap (`CAS`), `plan_hash` integrity verification, uniform `HTTP 410` expiry enforcement, and startup recovery (`SIMULATION_RUNNING -> INTERRUPTED_BY_RESTART`).

---

## 4. Technical Stack & Consolidated System Architecture

| Layer | Technologies & Key Modules |
| :--- | :--- |
| **AI / ML & Feature Engineering** | Python `3.12.10`, PyTorch (`>=2.2.0`), NumPy, Pandas, SciPy, scikit-learn (`StandardScaler`, Ridge, LogisticRegression, HistGBM), joblib, Scapy (`src/shield_rca/telemetry/`, `network_state/`, `world_model/`, `evaluation/`, `forecasting_research/`) |
| **Agent Orchestration & Safety** | LangGraph state-machine contract (`ShieldLangGraph`), Pydantic v2 (`AgentState`), `CommanderAgent`, `GuardianSafetyEngine v4.2.0`, `SafeSimulationEnvironment`, `PostRemediationVerifier`, `RLMReflectionEngine` |
| **Backend API & Streaming** | FastAPI (`>=0.115.0`), Starlette, Uvicorn (`>=0.30.0`), WebSockets (`>=13.0`), `SecurityBoundaryMiddleware`, `8` modular FastAPI routers (`95` HTTP method-path pairs / `94` paths + `1` WS `/api/v1/monitor/ws`) |
| **Persistence & Forensic Integrity** | SQLite 3 (WAL mode, schema `v2`, `11` domain tables + `schema_migrations` + internal `sqlite_sequence` = `13` tables in `artifacts/incidents/cyberheal.db`), SHA-256 hash-linked `audit_events` + `blockchain.json`, JSONL RLM/shadow logs |
| **Frontend SOC Console** | React `18.3.1`, Vite `6.4.3` (`1,618` transformed modules), Tailwind CSS `3.4.17`, Lucide React (`0.475.0`), Axios (`1.7.9`), pure light-theme (`rgb(248, 250, 252)`), `5` nav groups / `18` UI modules, `Ctrl+K` command palette |
| **Testing & QA Harness** | pytest (`510 passed, 0 failed, 0 skipped` with CTU-13; `507 passed, 3 conditional skips` default), Playwright + Chromium headless Chrome verification, `START_TRINETRA.bat` / `start_trinetra.ps1` |

```mermaid
flowchart LR
  subgraph Telemetry["1. Offline Telemetry Sources (SAFE_MODE=True)"]
    PCAP["PCAP / Live Replay"]
    CSV["CICFlowMeter CSV (2017/2018)"]
    NF["CTU-13 Argus Native NetFlow (14-D)"]
  end

  subgraph Extraction["2. Feature & State Encoders"]
    F78["78-D Canonical Flows"]
    S280["280-D State (5 Groups, W=20)"]
    S31["31-D -> 65-D Isolated NetFlow Boundary"]
  end

  subgraph Intelligence["3. Forecasting & Correlation"]
    WM["Active World Model (best_model.pt) + Shadow Cand C"]
    RISK["RiskEstimator + StageMapper + State Delta XAI"]
    GATE["PredictiveTriggerGate + 6-Signal Correlator"]
  end

  subgraph CyberHeal["4. CyberHeal Multi-Agent & Persistence"]
    CMD["CommanderAgent & ShieldLangGraph (11+4 Classes)"]
    GUARD["GuardianSafetyEngine (18 Checks) + Human plan_hash Gate"]
    SIM["SafeSimulationEnv -> TRR Verifier -> Offline RLM"]
    DB["SQLite WAL v2 + SHA-256 Audit Chain"]
  end

  UI["5. 18-Module React Console (WS Ticket + Operator Token)"]

  PCAP --> F78 --> S280
  CSV --> F78
  NF --> S31
  S280 --> WM --> RISK --> GATE
  S31 --> GATE
  GATE --> CMD --> GUARD --> SIM --> DB
  DB --> UI
  WM --> UI
```

---

## 5. End-to-End Operational & Research Workflow

1. **Telemetry Ingestion:** Users replay synthetic/historical PCAPs (`Traffic Replay Studio`) or submit CSV/PCAP/NetFlow payloads (`/api/v1/predict/pcap`, `/csv`, `/state`, `/flow`, `/api/v1/netflow/analyze`).
2. **Feature & Window Encoding:** `flow_features.py` extracts 78-D vectors; `StateEncoder` builds rolling 280-D vectors across `5` canonical groups (`W=20` flows, `stride=10`, zero IPs/labels). Argus CTU-13 `.binetflow` routes separately through `netflow_surrogate` (`14 -> 31 -> 65-D`).
3. **World Model Inference & Shadow Isolation:** `PredictiveService` invokes `best_model.pt` (`143,816` params) across `k in {1, 3, 5}`. Separately, offline scripts/shadow paths invoke `TemporalContextResidualModel` (`Candidate C`, `195,912` params) on detached state copies with `state_scaler.joblib` (`91c97144...`).
4. **Risk, Stage, XAI & Trigger Gating:** `PredictiveRiskEstimator` computes bounded `[0, 1]` group-weighted drift risk; `AttackStageMapper` maps network-observable drift without fabricating MITRE IDs; `ForecastExplainabilityEngine` computes exact `State Delta Attribution`; `PredictiveTriggerGate` classifies `NO_TRIGGER`, `HUMAN_REVIEW`, or `AUTO_TRIGGER` (enforcing `HUMAN_REVIEW` for `ActionSafety.GUARDED` and `UNKNOWN` stages).
5. **CyberHeal Multi-Agent Lifecycle:** Triggered/correlated threats pass through `CommanderAgent` and `ShieldLangGraph` (`Intake` -> `Sentinel` -> `ThreatIntel` -> `Causor` -> `Planner` -> `Guardian` -> `ApprovalGate` -> `Executor` -> `Verifier` -> `ReflectiveLearning` -> `Scribe`), persisting every execution, Guardian verdict, SHA-256 `plan_hash` approval, simulation before/after metrics, TRR outcome, and hash-linked audit record into SQLite.
6. **Dashboard Visualization & Forensics:** All 18 UI modules synchronize via REST polling plus authenticated WebSocket `/api/v1/monitor/ws` (`ws_ticket`), enabling operator lock/unlock, dossier inspection (`11` tabs), and signed/structured export (`JSON`, `CSV`, `MD`, `PDF`).

---

## 6. Chronological Evolution (Phase 0 through Phase 5.3)

| Phase | Core Achievement & Forensic Outcome | Verification Milestone |
| :--- | :--- | :--- |
| **Phase 0 – 0.2** | Audited initial prototype; uncovered unscaled synthetic `best_model.pt`, absent CIC-2017 CSV columns (`Timestamp`, `Src IP`, `Src Port`, `Protocol`), and `Inf`/`NaN` hazards; established Protocols A/B/C. | `345 passed` (P0/P0.2); `best_model.pt` frozen. |
| **Phase 1 – 1.3** | Built streaming `CicIds2017Adapter` (`2,830,628` usable flows), causal `(T-1)+k_max` window isolation, and `CandidateArtifactManager`. | `376 passed, 3 skipped`. |
| **Phase 2 – 2.3** | Trained full CIC-IDS2017 candidates; P2.2/2.3 discovered & bounded Feature 276 (`<= 100.0`) & Feature 275 (`<= 1000.0`), fixed window label propagation, and trained `Candidate C` (`candidate_model.pt`). | `383 passed, 3 skipped`. |
| **Phase 2.4 – 2.9** | Built `ShadowWorldModelWrapper` (`11/11` fault-injection tests), corrected historical mislabeling/base-rate fallacies (Infiltration `92.7%–97.2%` FDR), confirming Candidate C stays `UNPROMOTED`. | `396 passed, 3 skipped`. |
| **Phase 3.4.2** | Enforced 31-D NetFlow finiteness, 100-permutation controls (`~0.500`), causal temporal adjacency (reducing Scenario 10 false Tier-3 host proposals `103 -> 0`), and $TTD \ge 0$ vs $< 0$ honesty. | Bit-identical checkpoints preserved. |
| **Phase 4.1** | Formalized 7-model benchmark (`MODEL_REGISTRY.json`) on `105,645` Protocol A pairs; Candidate C failed Botnet ROC-AUC (`0.5604 < 0.70`) -> **Option B (`UNPROMOTED`)**. | `458 passed, 3 skipped`. |
| **Phase 4.2** | Completed WAL SQLite `v2` (`11` domain tables), `GuardianSafetyEngine v4.2.0` (18 checks), `SafeSimulationEnvironment`, `14->31-D` Argus boundary, and 11-tab incident dossiers. | `472 passed, 3 skipped`; `18/18` UI modules. |
| **Phase 4.3** | Causal pre-onset validation across `39,040,445` flows (`3` datasets); clock-repaired CSE-2018 & CTU-13; permutation negative controls; `/api/v1/research/*` read-only endpoints. | Decision B: partial signal (`3/7` CSE-2018 Known, `0/5` Unseen). |
| **Phase 4.4** | Hardened API boundary (`SecurityBoundaryMiddleware`), upload/CSV/PCAP bounds, non-bypassable Guardian fixes (`V-003`/`V-008`), backup tamper refusal, lazy React bundles. | `495 passed, 3 skipped`. |
| **Phase 5.0** | Release engineering, `START_TRINETRA.bat` / `STOP_TRINETRA.bat`, mandatory operator token, atomic CAS, crash recovery validation. | `501 passed, 0 skipped` (with CTU-13); `95` HTTP pairs. |
| **Phase 5.1 – 5.2** | Reconciled 15 consistency discrepancies; isolated `tests/conftest.py` (`cyberheal.db` untouched at `257` incidents); full E2E scenarios (`SCEN-01..11`) surfaced 3 code bugs (`F-04`, `F-10`, `F-14`) & untested Demo E. | `504` / `507 passed`. |
| **Phase 5.3** | Fixed WS tickets (`F-14`), uniform `HTTP 410` (`F-10`), `ActionSafety.GUARDED` + stage aliases (`F-04`), 4-checkpoint launcher check (`F-07`), and Demo E crash/WS reconnect (`F-16`); `6/6` Demos `PASSED`. | **`510 passed, 0 failed, 0 skipped`** (`TRINETRA_CTU13_DIR`), **`507/3`** default; **`READY WITH CONDITIONS`**. |

---

## 7. Summary of Limitations & Future Roadmap

Detailed quantitative limitations and the prioritized roadmap live in [TRINETRA_RESEARCH_LIMITATIONS_AND_FUTURE_ROADMAP.md](file:///D:/TRINETRA/TRINETRA-main/TRINETRA_RESEARCH_LIMITATIONS_AND_FUTURE_ROADMAP.md):
- **Primary Unscaled Risk Compression:** Frozen `best_model.pt` produces compressed raw risks (`0.0543–0.1296`) on raw CIC-2017/2018 slices due to physical vs synthetic scale (`state_scaler` max mean diff `1.181e8`).
- **Pre-Onset Unseen Generalization:** Known-family warning recalls (`42.86%` on CSE-2018 at `46.8 FW/1k`, `52.4%` CTU-13 `G_MultiSignal`) drop to **`0/5`** on unseen CSE-2018 Bot/Infiltration and **`0/3`** on unseen CTU-13 `NSIS.ay`/`Sogou`, while split-conformal coverage drops `90.5% -> 73.3%–82.6%` under CSE-2018 shift.
- **No Native Kernel Capture Driver Locally:** Local environment uses offline PCAP, CSV, and Argus replay (`No libpcap provider available`).
- **Next Research Tracks:** Adaptive conformal inference under shift, multi-scale cadence-invariant forecasting (`30sBins` recovery), entity-longitudinal `FW/hr` suppression, open-set botnet features, and optional EDR host telemetry fusion.
