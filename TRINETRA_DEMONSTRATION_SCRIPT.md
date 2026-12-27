# TRINETRA — Hackathon Demonstration & Presentation Scripts (Phase 5.4)

**System Scope:** Authorized Offline SIH26153 Research Demonstration (`SAFE_MODE=True`, `127.0.0.1`)  
**Quick Start Commands:**
- Preflight Check: `.\START_TRINETRA.bat -CheckOnly` (`EXIT_CODE=0`, verifies Python, Node, `4/4` checkpoint SHA-256 hashes, `cyberheal.db` chain, and local datasets)
- Start Offline Stack: `.\START_TRINETRA.bat` (Backend `:8000` + Vite Preview UI `:5173`)
- Retrieve Operator Token: `Get-Content artifacts\runtime_logs\.trinetra_operator_token`
- Isolated Full Auto-Verification (zero touch on `cyberheal.db`): `.\.venv\Scripts\python.exe scripts\run_phase5_3_offline_demos.py`
- Clean Shutdown: `.\STOP_TRINETRA.bat`

---

## Script 1 — Two-Minute Project Introduction

> "Good afternoon, honorable judges. We are presenting **TRINETRA** (*Predictive Autonomous Cyber Defence & Self-Healing System*) built for **SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data**.
>
> Traditional SOC pipelines suffer from two systemic problems: they react *after* an attack has already degraded service, and blind automated blocking risks knocking offline critical infrastructure like domain controllers or gateways.
>
> TRINETRA addresses both challenges through three strictly separated architectural planes. First, our **World Model Plane** deterministically converts 78-dimensional flow telemetry into a leak-free, IP-free **280-dimensional network state** across 5 semantic groups, forecasting multi-horizon state evolution across $k = 1, 3, 5$ windows (`StateResidualDynamicsModel` active; `TemporalContextResidualModel` Candidate C evaluated in detached shadow mode). Next, a **Predictive Trigger Gate** and deterministic **State Delta Attribution** (`NOT SHAP`) normalize network-observable attack stages while strictly prohibiting fabricated MITRE IDs or guessing host-internal exploitation from passive packets.
>
> Whenever an anomaly crosses risk, confidence, and evidence thresholds—or requests `HUMAN_REVIEW` for `GUARDED` actions—**CyberHeal** orchestrates **15 implemented classes** (`11` LangGraph workflow nodes + `4` orchestrator/gate classes) backed by an unbypassable **18-check Guardian Safety Engine**, SHA-256 `plan_hash` human authorization, an isolated in-memory **5-action simulation environment (`SAFE_MODE=True`)**, Threat Reduction Ratio verification, offline Reflective Learning, and a hash-linked WAL SQLite forensic store (`11` domain tables).
>
> Everything is verified end-to-end across **39.04 million audited network flows**, **510 passing tests (0 failed, 0 skipped with CTU-13)**, **18/18 light-theme UI modules**, and **6/6 automated offline demonstrations**—with full scientific transparency on where passive pre-onset forecasting works and where Candidate C intentionally remains unpromoted."

---

## Script 2 — Five-Minute Live Working Demonstration (`Demos A–F`)

1. **[0:00 – 0:45] Startup, Auth & Health (`127.0.0.1:5173`):**
   - Show terminal output of `.\START_TRINETRA.bat -CheckOnly` (`4/4` checkpoints bit-identical, `DB_OK incidents=257 chain_valid=True`).
   - Open `http://127.0.0.1:5173`. Point out the clean light theme, `SAFE_MODE ACTIVE` badge, and **Unlock** button. Paste the local token from `.trinetra_operator_token` -> highlight `Operator` status and `API ● WS ●` live green/blue connection (`ws_ticket` handshake with zero `403` errors).
2. **[0:45 – 1:30] Demo A — Benign Activity & Zero False Containment:**
   - Open **Traffic Replay Studio**, start replay of `synthetic_trace.pcap` (and reference CIC-IDS2017 Monday benign CSV check: `peak_risk = 0.0683–0.0979`, `trigger_decision = NO_TRIGGER`, `false_positive_containment = false`).
   - Briefly show **Network Monitoring** and **Network Topology** updating live host & flow visibility.
3. **[1:30 – 2:25] Demo B — Pre-Onset Trajectory, Stage Normalization & Trigger Handoff:**
   - Open **World Model** (`State Explorer`, `Forecast Explorer`, `Pre-Onset Validation (P4.3)` tabs).
   - Explain real CSE-CIC-IDS2018 CSV trajectory attribution (`active_mean_last`, `fwd_avg_pkts_per_bulk_mean`, `fwd_header_length_mean`), Phase 4.3 `H=300s` known-family lead times (`HOIC 90s`, `Brute Force-XSS 120s`, `LOIC-UDP 150s`), and Trigger Gate normalization (`C2_COMMUNICATION -> INFILTRATION`, `ActionSafety.GUARDED -> HUMAN_REVIEW` -> `INC-PRED-*`).
4. **[2:25 – 3:25] Demo C — Full CyberHeal Incident Lifecycle (`SAFE_MODE=True`):**
   - Open **Incident Management** (or correlate an incident & open its **11-tab Dossier Drawer**).
   - Walk through **Agent Timeline** (`Diagnosis -> ThreatIntel -> Causor -> Planner -> Guardian -> HumanGate -> Executor -> Verifier -> FinalStatus -> Scribe`), **Simulation Execution** (`COMPLETED_SIMULATED`, `real_os_mutated=false`), **Verification** (`VERIFIED_SIMULATED`), **Audit & Hash Chain**, and click `JSON`/`PDF` export (`HTTP 200`).
5. **[3:25 – 4:15] Demo D & Demo E — Safety Vetoes, `409`/`410` Enforcement & Recovery:**
   - Open **Guardian & Safety** + **Human Approvals**: show `CRITICAL` asset quarantine blocked (`PROTECTED_ASSET`, `0` simulations), explain tampered `plan_hash` (`409`), unauthenticated (`401`), and Phase 5.3 uniform expired approval (`HTTP 410 Gone` on both `/approve` and `/execute`).
   - Mention verified Demo E crash recovery (`SIMULATION_RUNNING -> INTERRUPTED_BY_RESTART` on cold boot with automatic authenticated WS ticket reconnect).
6. **[4:15 – 5:00] Demo F — Honest Science, Shadow Isolation & Close:**
   - Open **World Model -> Model Governance** and **Analytics & Research**: show Candidate C status **`UNPROMOTED (ISOLATED SHADOW ONLY)`**, `Botnet ROC-AUC = 0.5604 < 0.70`, `0/5` unseen CSE-2018 warning misses, `100x` permutation controls (`~0.500`), and emphasize `SAFE_MODE=True`.

---

## Script 3 — Ten-Minute Deep Technical Presentation Script

- **[0:00 – 1:30] Context, SIH26153 Gap & System Design:** Introduce the 3 decoupled planes (`World Model`, `31-D Native Argus Boundary`, `CyberHeal Operational Plane`), explain why separating CICFlowMeter `78->280-D` from CTU-13 `14->31->65-D` eliminates silent tensor corruption, and summarize the `39,040,445`-flow multi-dataset audit.
- **[1:30 – 3:45] World Model Mathematics, Leakage Proof & Candidate C Forensics:** Walk through the 5 canonical groups (`150+48+66+6+10`), residual conditioning ($\hat{S}_{t+k} = S_t + \Delta\hat{S}(S_t, k, \Delta\tau)$), Phase 2.2/2.3 Feature 276 (`<=100.0`) fix (`-99.99%` benign error drop), `7`-model Protocol A comparison (`0.2354` Candidate C vs `0.2937` Prod vs `0.2853` Persistence, `+19.85%`, `p_Holm=0.0150`), and why **`StandardScaler` divergence (`1.181e8`)** explains low raw risk (`~0.068–0.098`) on frozen synthetic `best_model.pt`. Highlight why Candidate C stays `UNPROMOTED` (`Botnet ROC-AUC 0.5604`, `CSE-2018 30sBins -3.04%`, `Unseen 0/5` & `0/3`).
- **[3:45 – 5:45] CyberHeal Orchestration, Security & Persistence:** Detail `CommanderAgent` + `ShieldLangGraph` (`11+4=15` classes), contrast deterministic workflow rules vs ML inference, review the **18 Guardian safety checks (`v4.2.0`)**, cryptographic `plan_hash` + SQLite CAS + `HTTP 410` expiry, `SafeSimulationEnvironment` virtual state dicts, WAL SQLite `v2` (`11` domain tables + `schema_migrations`), SHA-256 `audit_events` chain (`801` events), and Phase 5.3 single-use WS ticket security.
- **[5:45 – 8:30] Guided Walkthrough Across UI & Demos A–F:** Demonstrate the 5-group light UI (`18/18` modules), Replay (`Demo A`), World Model + P4.3 tabs (`Demo B`), CyberHeal Dossier + exports (`Demo C`), Guardian + Expiry (`Demo D`), Recovery (`Demo E`), and Research Benchmark disclosure (`Demo F`).
- **[8:30 – 10:00] Empirical Honesty, Readiness & Roadmap:** Present `510/510` passing CTU-13 pytest suite (`507/3` default), negative permutation controls (`0.476–0.506`), conformal shift coverage drop (`90.5% -> 73.3%`), formal verdict **`READY WITH CONDITIONS`**, and future `P1–P6` research tracks (Adaptive Conformal Inference, multi-scale cadence training, entity-longitudinal `FW/hr` control, EDR fusion).
