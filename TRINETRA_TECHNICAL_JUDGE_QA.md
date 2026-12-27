# TRINETRA — Technical Judge Q&A Reference (`45` Verified Q&As)

**Scope:** Evidence-based answers grounded strictly in TRINETRA Phase 0–5.4 code, configs, tests, and evaluation artifacts (`SAFE_MODE=True`, Candidate C `UNPROMOTED`).

---

## Section A: Problem Statement & Architecture (`Q01–Q10`)

1. **Q1: How does TRINETRA differ from a standard threshold-based IDS or SIEM?**  
   *A:* Signature IDS/SIEM systems alert on single flows/rules post-hoc. TRINETRA maps sequences of 78-D flows (`W=20`) into a leak-free 280-D behavioral state, forecasts multi-horizon state deltas ($k=1,3,5$), decomposes feature-group attribution (`State Delta Attribution`), gates escalation through `PredictiveTriggerGate`, and executes non-bypassable Guardian-verified simulation workflows (`SafeSimulationEnvironment`) with hash-linked audit persistence.
2. **Q2: Why do you maintain three separate architectures instead of one end-to-end model?**  
   *A:* To enforce strict domain & safety boundaries: (1) the `280-D` CICFlowMeter World Model (`best_model.pt` active; `Candidate C` shadow), (2) an isolated `14->31->65-D` Native Argus NetFlow boundary for CTU-13 (`world_model_280d_compatible=False`), and (3) deterministic CyberHeal orchestration (`SAFE_MODE=True`). Combining mismatched schemas silently corrupts predictions.
3. **Q3: Is your 280-D state vector `4 x 70-D`?**  
   *A:* No—earlier docs mistakenly wrote `4x70`, which Phase 5.1 corrected directly against [state_schema.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/network_state/state_schema.py). The true layout has **5 asymmetric canonical groups**: Continuous (`30x5=150`), TCP Flags (`12x4=48`), Shape (`33x2=66`), Endpoint structural (`6`), and Macro (`10`), totaling `280-D`.
4. **Q4: How many HTTP API endpoints and WebSocket streams exist, and why do docs cite both 94 and 95?**  
   *A:* OpenAPI introspection confirms **`95` HTTP `(method, path)` pairs** spanning **`94` unique HTTP paths** (because `/api/v1/incidents` serves both `GET` and `POST`), plus **`1` WebSocket endpoint** (`/api/v1/monitor/ws`), totaling `96` rows in [TRINETRA_BACKEND_API_INVENTORY.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/final_project_completion/phase5_0/TRINETRA_BACKEND_API_INVENTORY.csv).
5. **Q5: Why is `cyberheal_v42_router` registered before `incident_router` in `configs/api/main.py`?**  
   *A:* Static paths like `/api/v1/incidents/filter` must match before parameterized `/api/v1/incidents/{incident_id}`, preventing FastAPI from treating `"filter"` as an `incident_id`.
6. **Q6: Why does live SQLite inspection report `13` tables while schema docs say `11` or `12`?**  
   *A:* `CyberHealDatabase` creates **11 domain tables** (`incidents` through `replay_sessions`) plus `schema_migrations` (= **`12` application tables**); SQLite automatically creates a 13th internal `sqlite_sequence` table because `audit_events.seq` uses `AUTOINCREMENT`.
7. **Q7: Does TRINETRA work completely offline without internet or cloud APIs?**  
   *A:* Yes. `TRINETRA_OFFLINE_ONLY=true` disables cloud Omium calls (`tracing.py` logs locally under `TRINETRA_TRACE_DIR`), ThreatIntel reads offline JSON stores, `assets`/checkpoints load from disk, and frontend assets bundle locally via Vite (`1,618` modules).
8. **Q8: Why did `STOP` / `START` checks report `No libpcap provider available`?**  
   *A:* The Windows environment does not install kernel Npcap/WinPcap drivers (`scapy` warning). Offline demonstrations run via PCAP file parsing, `TrafficReplayStudio`, CSV adapters, and CTU-13 `.binetflow` ingestion.
9. **Q9: Can pytest or offline demos corrupt live operational data in `cyberheal.db`?**  
   *A:* No. `tests/conftest.py` redirects 10 state paths to temporary directories and aborts if `TRINETRA_DB_PATH` points to live `cyberheal.db`; `scripts/run_phase5_3_offline_demos.py` copies the DB to a temp folder, verified bit-identical (`sha256: 487804d4...`, `257` incidents, `801` audit events).
10. **Q10: What happens when `/incidents/correlate` receives duplicate rapid alerts for the same host and threat?**  
    *A:* `CyberHealDatabase.compute_dedup_key` hashes `(replay_session, host_ip, threat_category, evidence_type, 5-min UTC bucket)` to deduplicate duplicate alerts deterministically and return `"deduplicated": true` with the existing dossier.

---

## Section B: World Model, Features & Mathematics (`Q11–Q22`)

11. **Q11: Why predict residual state $\Delta\hat{S} = \hat{S}_{t+k} - S_t$ instead of raw $S_{t+k}$ directly?**  
    *A:* Network traffic shows strong short-horizon autocorrelation; residual prediction centers the target around zero changes, easing optimization and exposing direct anomaly drift ($\|\Delta\hat{S}\|$) while comparing fairly against `PersistenceBaseline` ($\Delta\hat{S} = 0$).
12. **Q12: Why does frozen `best_model.pt` output low risk (`0.054–0.130`) on raw CIC-IDS2017/2018 attack slices?**  
    *A:* Phase 2.4/5.2 proved `best_model.pt` (`StateResidualDynamicsModel`, `143,816` params) was trained on unit-scale synthetic vectors (`mean~0, std~1`), whereas `PredictiveService` passes unscaled physical `280-D` flow counts/bytes (`state_scaler.joblib` `max_mean_diff = 1.181e8` vs Candidate C). We keep `best_model.pt` frozen rather than silently swapping weights.
13. **Q13: Why wasn't Candidate C (`TemporalContextResidualModel`) promoted even though it improved Z-MAE by `+19.85%` over Production (`p_Holm = 0.0150`)?**  
    *A:* Under Phase 4.1 `ModelRegistry` promotion rules (`G1–G7`), forecasting gain alone is insufficient. Candidate C failed Protocol C detection gates: Friday Botnet `ROC-AUC = 0.5604` (`< 0.70` required), Botnet `FPR = 0.0142` (`> 0.01` cap), and Precision `15.17%` Botnet / `4.12%` Infiltration (`< 25%` required).
14. **Q14: Did you evaluate GRU and GRU+Attention architectures, and how did they compare to `TemporalContextResidualModel`?**  
    *A:* Yes (`Phase 2.1` / `4.1`, `105,645` pairs): `GRUDynamicsWorldModel` (`291,912` params) scored `0.243309` Z-MAE (`+14.71%` vs Pers), `GRUAttentionDynamicsWorldModel` (`324,936` params) scored `0.241468` (`+15.36%`), whereas group-gated `TemporalContextResidualModel` (`Candidate C`, `195,912` params) achieved `0.235423` (`+17.48%` vs Pers, `+19.85%` vs Prod) with smaller parameter count.
15. **Q15: Why does `LinearDynamicsBaseline` (`Ridge alpha=10`) have lower Z-MSE (`0.8524`) than Candidate C (`1.0412`) despite higher Z-MAE (`0.2724` vs `0.2354`)?**  
    *A:* L2 Ridge minimizes squared error globally, reducing heavy-tail squared leverage on outlier jumps, whereas Candidate C optimizes Huber + MAE loss, producing sharper typical-step fidelity (`median AE 0.2128` vs `0.2580`, `Z-MAE 0.2354` vs `0.2724`).
16. **Q16: How did you discover and fix the Feature 276 anomaly spike in Phase 2.2/2.3?**  
    *A:* Phase 2.2 audit revealed `macro_syn_ack_ratio` (index 276) divided by `1e-6` when ACK=0, spiking to `45,000+` and causing `3,433.14` benign residual error. Phase 2.3 clamped Feature 276 `<= 100.0` and Feature 275 `<= 1000.0`, slashing benign Feature 276 error by **`99.99%`** to `0.3402`.
17. **Q17: Is explainability computed using SHAP?**  
    *A:* No—and our code explicitly documents `NOT SHAP`. [explainability.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/explainability.py) uses deterministic **State Delta Attribution**, decomposing exact predicted feature changes $\hat{S}_{t+k} - S_t$ across all 280 dimensions and 5 feature groups with zero stochastic approximation.
18. **Q18: Why did `StateResidualDynamicsModel` fail `(str, Enum)` string comparison on Python 3.12 in TriggerGate before Phase 5.3?**  
    *A:* In Python 3.12, calling `str(AttackStage.IMPACT)` on an `(str, Enum)` subclass produces `"AttackStage.IMPACT"` unless `isinstance(x, AttackStage)` is checked *before* `isinstance(x, str)`. Phase 5.3 fixed this order in `trigger_gate.py`.
19. **Q19: Why do you map `EXPLOITATION` -> `AttackStage.UNKNOWN` instead of `IMPACT`?**  
    *A:* Passive flow/packet headers cannot inspect kernel syscalls or memory exploitation. Mapping `EXPLOITATION` to `UNKNOWN` ensures `PredictiveTriggerGate` fails safely to `HUMAN_REVIEW` rather than assuming host compromise certainty.
20. **Q20: What scaler class is saved in `state_scaler.joblib`—`RobustScaler` or `StandardScaler`?**  
    *A:* Scikit-learn **`StandardScaler`** (verified across both `artifacts/world_model/state_scaler.joblib` and Candidate C's `state_scaler.joblib` during the Phase 5.1 release audit).
21. **Q21: Why does `Candidate C` degrade on `CSE-CIC-IDS2018_30sBins` (`-3.04%` to `-24.64%` vs Persistence) while beating Persistence by `+8.82%` on `CROSS_2017_TO_2018_WIN20`?**  
    *A:* `Candidate C` was trained on homogeneous 20-flow sliding windows (`W=20`, CIC-IDS2017). Aggregating traffic into fixed `30s` chronological time bins dramatically changes counter magnitudes (`flow_duration`, byte sums) and variance regimes (`post-onset Z-MAE 22.73`), proving cadence mismatch limits zero-shot generalization.
22. **Q22: How does `ShadowWorldModelWrapper` prevent impacting live runtime latency or state?**  
    *A:* It clones (`deep-copies`) detached state tensors, applies Candidate C's isolated `StandardScaler` (`91c97144...`), logs telemetry to isolated shadow JSONL queues without touching `PredictiveService` triggers or CyberHeal orchestration, and exposes telemetry read-only via `/api/v1/dashboard/world-model/shadow`.

---

## Section C: Datasets, Training & Pre-Onset Scientific Evidence (`Q23–Q32`)

23. **Q23: How many total raw network flows did you audit across all datasets?**  
    *A:* **`39,040,445` raw flows** verified directly in `DATASET_INVENTORY.csv`: `CIC-IDS2017` (`2,830,743` raw / `2,830,628` usable across 8 CSVs), `CSE-CIC-IDS2018` (`16,233,002` across 10 CSVs), and `CTU-13` (`19,976,700` across 13 Argus `.binetflow` captures).
24. **Q24: Why wasn't CIC-IDS2017 evaluated in physical pre-onset seconds ($H=300s$)?**  
    *A:* CIC-IDS2017 CSVs lack exact wall-clock millisecond timestamps (`FLOW_ORDER_INDEX_NO_WALLCLOCK`). Rather than fabricating wall-clock seconds, Phase 4.3 evaluated CIC-IDS2017 strictly in discrete `k=1, 3, 5` window horizons and used wall-clock `CSE-CIC-IDS2018` and `CTU-13` for $H=30s/300s$ pre-onset timing.
25. **Q25: What timestamp bug did you fix in `CSE-CIC-IDS2018`?**  
    *A:* CSE-CIC-IDS2018 CSV timestamps used 12-hour formatting wrapping AM/PM cleanly only within sessions, plus `1970` epoch artifacts and missing columns (`Thuesday-20-02` `84` columns including `Flow ID`/`Src IP`). Phase 4.3 reconstructed monotonic 12h daytime wallclocks, stripped IPs, and gated availability via $t_{\text{avail}} = t_{\text{start}} + \max(\text{duration}, 0)$.
26. **Q26: How did you prove your models aren't memorizing target IP addresses or future timestamps?**  
    *A:* Zero IP/MAC/hostname features exist in `280-D` states; zeroing all `22` CTU-13 host context columns shifted `D_Causal_Logistic` AUC only `0.4512 -> 0.4334`; and **`100x` permutation controls** + input/temporal shuffles collapsed CSE-2018 AUC (`0.6019`) strictly to chance (`0.4796–0.5062`, $p \le 0.0385$).
27. **Q27: Do you claim TRINETRA predicts every unseen attack minutes before it begins?**  
    *A:* **No.** Honestly, Phase 4.3 showed **`3/7` (`42.86%`)** pre-onset warnings (`120.0s` median: `HOIC 90s`, `Brute Force-XSS 120s`, `LOIC-UDP 150s`) on `CSE-CIC-IDS2018 Known_Test_Days` and **`11/21`** on `CTU-13 Known` (`Neris 180s`, `Rbot 150s`), while **unseen attack families yielded `0/5` on `CSE-2018` (`Bot`, `Infiltration`, `ROC-AUC = 0.5567`) and `0/3` on `CTU-13` (`NSIS.ay`, `Sogou`)**.
28. **Q28: Why does Thursday Infiltration (`0.7951` ROC-AUC) fail operational deployment (`Precision = 0.0412`)?**  
    *A:* Base-rate fallacy (`36` attack flows among `288,602` rows = `70 / 28,855` pairs = `0.24%` prevalence). Even a small `0.97%` FPR generates `279` false positives vs `12` true positives (`95.9%` false discovery rate), validating Phase 2.8/4.1 refusal to auto-trigger on it.
29. **Q29: How do false warning rates (`FW/1k` and `FW/hr`) affect usability?**  
    *A:* Uncalibrated drift (`F_CandC_WM_ExAnte_Drift`) generates `24.52–46.81 FW/1k` (`~2.9–5.9 FW/hr`), too noisy for autonomous triggering; validation calibration drops `CSE-2018` to `1.49 FW/1k` (`0.18/hr`) but loses recall on unseen days (`0/5`).
30. **Q30: What happened to conformal uncertainty intervals under cross-dataset shift?**  
    *A:* At $\alpha=0.10$, split-conformal coverage matched target on `CIC-IDS2017 Test` (`90.54%–90.98%`) but fell to **`73.34%–82.63%`** under `CSE-CIC-IDS2018` domain shift, proving online adaptive quantile updates (`P1` roadmap) are needed.
31. **Q31: Why are there `3` skipped tests in `pytest` without `TRINETRA_CTU13_DIR` vs `510 passed` with it?**  
    *A:* `tests/test_phase11b_ctu13_benchmark.py` lines `68, 139, 159` skip gracefully when extracted Scenario 5 `.binetflow` files are absent from default workspace paths (`only CTU13.zip` / isolated folder `D:\TRINETRA\isolated_ctu13_binetflow`). Setting `TRINETRA_CTU13_DIR` runs all `510` tests with `0` skips.
32. **Q32: Can Native CTU-13 NetFlow (`14-D -> 31-D`) trigger CyberHeal?**  
    *A:* Yes via behavioral host scoring and correlation (`SCEN-10` flagged `14` hosts in Scenario 5 and `8` in Scenario 10 into `MultiSignalCorrelationEngine` cases), while keeping `world_model_280d_compatible = False` cleanly isolated from `best_model.pt`.

---

## Section D: CyberHeal Agents, Safety, Security & UI (`Q33–Q45`)

33. **Q33: Are the 15 CyberHeal agents powered by GPT/Gemini LLM prompts?**  
    *A:* **No.** All `11` LangGraph `BaseAgent` nodes (`langgraph_core.py`) and `4` orchestrator/helper classes (`agent_orchestrator.py`) are deterministic rule-, threshold-, and policy-driven state transformers (`AgentState -> AgentState`), guaranteeing zero prompt-injection risk, reproducible timings, and offline reliability.
34. **Q34: Why do docs mention 11 nodes, 14 agents, and 15 classes?**  
    *A:* `ShieldLangGraph` contains **11 `BaseAgent` graph nodes** (the user's original 10 + `EscalationAgent`). Adding the **4** orchestrator/helper classes (`CommanderAgent`, `DiagnosisAgent`, `ApprovalGate`, `FinalStatusAgent`) yields **`15` total implemented classes**, displayed as `12` UI cards.
35. **Q35: Could a compromised CommanderAgent or manual API call bypass `GuardianSafetyEngine`?**  
    *A:* No. Both `GuardianAgent` and `/execute` / `/approve` / `SafeRemediationExecutor` verify `GuardianSafetyEngine v4.2.0` (`18` checks `G-01..G-18`) and `SAFE_MODE=True`. In Phase 4.4 (`V-003`/`V-008`), legacy bypass defaults were eliminated and Guardian vetoes raise `PermissionError` (`HTTP 403`).
36. **Q36: What protects Critical infrastructure assets like Domain Controllers (`10.0.0.10`)?**  
    *A:* Check `G-05` (`protected_asset_check`) blocks disruptive actions (`QUARANTINE_SERVICE`, `RESTART_SERVICE`) against `CRITICAL` assets in `AssetContextStore`, forcing `PROTECTED_ASSET` / `BLOCKED_BY_GUARDIAN` with **`0` simulations executed** (proven in `Demo D`).
37. **Q37: How do you prevent race conditions or plan tampering between human approval and execution?**  
    *A:* `PlannerAgent` computes a SHA-256 `proposal_hash` (`plan_hash`); `CyberHealDatabase.transition_approval_status_atomic` performs SQLite CAS (`WHERE authorization_status = 'PENDING'`); `/execute` acquires a per-approval `asyncio.Lock` and re-verifies `submitted_plan_hash == rec.plan_hash` + `verify_approval_plan_integrity()` (`HTTP 409` if tampered).
38. **Q38: What changed in Phase 5.3 for expired approvals (`F-10`)?**  
    *A:* Previously, `get_approval()` expired `PENDING -> EXPIRED` internally so `rec.is_expired` returned `False` and `/execute` threw `409` while `/approve` threw `400`. Phase 5.3 unified both `/approve`, `/reject`, `/cancel`, and `/execute` to return **`HTTP 410 Gone`**.
39. **Q39: How does browser WebSocket authentication work when `TRINETRA_LOCAL_AUTH_TOKEN` is set (`F-14`)?**  
    *A:* Browsers cannot set custom headers on `new WebSocket()`. Phase 5.3 added bounded (max `256`), single-use, `30s`-TTL CSPRNG `ws_ticket` tokens issued inside `POST /api/v1/auth/operator-verify` and consumed once on `/api/v1/monitor/ws?ticket=...`, keeping unauthenticated WS blocked (`0` 403 console errors after unlock).
40. **Q40: Is the `"RLM"` agent allowed to retrain or edit model weights dynamically?**  
    *A:* Strictly no. `RLM_AUTONOMOUS_MUTATION_FORBIDDEN = True` (`rlm_feedback.py`). `RLMReflectionEngine` writes deterministic `LearningRecommendation` records (`REVIEW_POLICY`, `NO_CHANGE`, etc.) to `reflective_learning_records` (`266` DB rows) and JSONL for human review (`PENDING_REVIEW -> ACCEPTED_FOR_RESEARCH`).
41. **Q41: How does `VerifierAgent` measure remediation success?**  
    *A:* `PostRemediationVerifier` computes the **Threat Reduction Ratio** $TRR = \frac{R_{\text{before}} - R_{\text{after}}}{R_{\text{before}} + \epsilon}$ inside `SafeSimulationEnvironment` and verifies both `TRR >= minimum_threat_reduction_ratio` and `risk_after <= maximum_residual_risk` (`VERIFIED_SIMULATED`).
42. **Q42: What happens if rollback itself fails during an emergency?**  
    *A:* Tested in `Demo D` (`simulate_rollback_failure=True`): verification/rollback transitions cleanly to **`ESCALATED`** (`HTTP 200`, logged in `audit_events`) so operators are alerted immediately instead of silently leaving a bad state.
43. **Q43: What happens if the server crashes mid-simulation (`Demo E`)?**  
    *A:* On backend restart (`19.93s` cold boot in Demo E), `CyberHealDatabase.recover_in_flight_after_restart()` moves dangling `SIMULATION_RUNNING` incidents to **`INTERRUPTED_BY_RESTART`**, validates the audit hash chain (`chain_valid=True`), and the UI automatically fetches a fresh `ws_ticket` to reconnect WebSockets cleanly.
44. **Q44: Is `blockchain.json` a real distributed blockchain?**  
    *A:* No—and we explicitly disclose this. `SimpleBlockchain` (`blockchain.py`) alongside SQLite `audit_events` (`801` chained rows) is a **local SHA-256 hash-linked tamper-evident audit ledger**, not a peer-to-peer consensus network.
45. **Q45: What does `ActionSafety.GUARDED` do across `TriggerGate` and CyberHeal?**  
    *A:* Added cleanly to [trigger_gate.py](file:///D:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/trigger_gate.py) in Phase 5.3 to align with `AgentState` and `models.py`: `GUARDED` actions never qualify for `AUTO_TRIGGER`, enforcing `HUMAN_REVIEW` escalation before simulation.
