# TRINETRA v1.0 — Technical Jury & SIH26153 Judge Q&A (`52 Questions`)

All answers below reflect directly verified implementation facts, audited corpus statistics (`39,040,445` flows), and `SAFE_MODE=True` measurements from TRINETRA v1.0 (`Phase 6.9.3`).

---

## Section A — Problem Framing, Data & Feature Engineering (Q1–Q10)

1. **Q: What makes TRINETRA fundamentally different from a signature-based IDS like Suricata or Snort?**  
   **A:** Signature IDS matches static payloads or flow rules *after* known exploits occur. TRINETRA encodes continuous aggregate traffic dynamics (`280-D Domain A` zero-IP representations across 20-flow or 30s causal windows) to forecast short-horizon state evolution (`k=1,3,5`), compute EVT/GPD tail anomaly probabilities, correlate 6 independent risk signals, and orchestrate reversible `SAFE_MODE=True` CyberHeal responses—while abstaining cleanly when unseen traffic leaves trained support.
2. **Q: Why does the 280-D state exclude source/destination IP addresses, MAC addresses, and hostnames?**  
   **A:** In `src/shield_rca/network_state/state_schema.py`, omitting IP/MAC/hostname identifiers prevents models from memorizing lab IP assignments (e.g., `192.168.10.50` attacker in CIC-IDS2017) and forces learning structural traffic dynamics across `150` continuous + `48` TCP-flag + `66` shape + `6` endpoint-diversity + `10` macro behavioral dimensions.
3. **Q: How are the 280 features organized?**  
   **A:** Five semantic groups: `30×5 = 150` continuous traffic statistics (mean/std/median/p90/p99), `12×4 = 48` TCP flag distributions, `33×2 = 66` packet/byte symmetry ratios, `6` endpoint/protocol entropy metrics, and `10` macro burst/idle indicators (`150 + 48 + 66 + 6 + 10 = 280`).
4. **Q: Why wasn't CTU-13 merged into the 280-D World Model?**  
   **A:** CTU-13 uses unidirectional Argus `.binetflow` NetFlow telemetry lacking bidirectional CICFlowMeter features. Padding incompatible telemetry into `280-D` introduces artificial missingness shortcuts. Instead, TRINETRA isolates CTU-13 in **Domain B** (`14-D -> 31-D` surrogate and `65-D` research TCNs) and stamps `world_model_280d_compatible = False` (`DEMO-3` & `S10`).
5. **Q: How many raw network flows were audited across your datasets?**  
   **A:** Exactly **`39,040,445` raw flows**: `2,830,743` (`CIC-IDS2017`), `16,233,002` (`CSE-CIC-IDS2018`), and `19,976,700` (`CTU-13` across 13 scenarios), materialized into `283,052` (CIC-17), `10,569` (CSE-18), and `15,802` (CTU-13) finite tensor rows.
6. **Q: Did you ever execute malware binaries shipped inside dataset directories?**  
   **A:** Never. Strict research rules forbid executing any binary inside dataset directories; only `.csv`, `.binetflow`, `.pcap`, and precomputed feature streams are read safely.
7. **Q: Why does CIC-IDS2017 have `N/A` pre-onset hazard supervision while CSE-CIC-IDS2018 and CTU-13 have active `30s–300s` hazard heads?**  
   **A:** Audited CIC-IDS2017 captures lack uniform synchronized wall-clock timestamp bins for exact 30s/300s onset horizons (`wallclock_timestamps = False`). Rather than fabricating wall-clock timestamps, TRINETRA masks `N/A` hazard loss on CIC-17 and supervises wall-clock hazard only on uniform `30s` bins in CSE-18 and CTU-13.
8. **Q: How did you guarantee zero train/test data leakage?**  
   **A:** Phase 6.8.2 verified `0` anchor overlaps across `train`, `val_es`, `calib`, and `StrictTest_Dev` (`198,036 / 21,130 / 21,029 / 42,369` on CIC-17), deprecated the legacy Phase 6.3 overlapping split (`33,546` overlaps), enforced day-level isolation on CSE-18 and scenario-level isolation on CTU-13, and fit every `symlog` + `StandardScaler` exclusively on training splits.
9. **Q: How are missing features handled at inference time?**  
   **A:** Through explicit `280-D` / `65-D` binary missingness masks, train-fitted constant-feature masks, and FiLM provenance conditioning (`G2`/`G3`), plus `symlog` compression (`sign(x)*log1p(|x|)`) so heavy-tailed flow counters stay bounded.
10. **Q: How does live packet capture avoid privacy leakage or disk bloat?**  
    **A:** Live monitoring (`Npcap 1.90` + `Scapy`) operates strictly metadata-only: zero packet payloads are stored, live runs require explicit UI/API operator authorization plus `>= 1.00 GB` free RAM, and all captured state uses the zero-identifier 280-D/31-D encoders.

---

## Section B — World Models, Forecasting & Scientific Honesty (Q11–Q24)

11. **Q: If Candidate C reduced CIC-IDS2017 forecasting Z-MAE by `17.48%` (`0.235423` vs `0.285287` Persistence), why wasn't it promoted to production?**  
    **A:** Because lower forecasting error (`MAE`) does not imply reliable threat classification! Candidate C failed mandatory detection gates: `15.17%` precision (`< 25%`), `0.5604` Botnet ROC-AUC (`< 0.70`), and `1.42%` FPR (`> 1.0%`). Governance automatically blocked promotion.
12. **Q: What model runs in active Production today (`prod_world_model`)?**  
    **A:** Frozen `StateResidualDynamicsModel` (`143,816` params, `artifacts/world_model/best_model.pt`, SHA-256 `78ed7a00...`) running in `49.45 ms` p50 pipeline latency (`0.76 ms` forward p50) as a continuous state reference feeding correlation & trigger rules.
13. **Q: Why keep all 25 experimental models (`C`, `D`, `E`, `F`, `G`) strictly `SHADOW_ONLY`?**  
    **A:** Because none yet achieves reliable cross-dataset unseen attack generalization (`CSE-18 Unseen` `G3` `0.5648` ROC-AUC; `CTU-13 Murlo` `G3` `0.5048`). Running them inside detached `ShadowIntelligenceService` allows live scientific measurement without risking false-positive autonomous containment.
14. **Q: How well does `G3_joint_domain_a` perform where evaluated fairly?**  
    **A:** On CIC-17 `StrictTest` it achieves **`0.8094` ROC-AUC**; on CSE-18 `KnownTest_Dev` **`0.7006` ROC-AUC** with calibrated **`0.0339` ECE** and **`0.7584` 30s / `0.6664` 300s** pre-onset hazard discrimination (`285.0s` median lead, `28.57%` event recall) at `11.59 ms` CPU P50 (`24.06 ms` GPU P50).
15. **Q: What happens when live traffic looks nothing like training data (e.g., unfamiliar consumer IPv6/UDP Wi-Fi bursts)?**  
    **A:** `G3` computes train-only diagonal Mahalanobis OOD distance and automatically raises **`AlertLevel.INSUFFICIENT_EVIDENCE`** (`DEMO-2` & Scenario `S12`). Under Guardian Rule #10 (`experimental_model_gate`), any OOD/abstained or experimental signal cannot authorize containment (`BLOCK_IP` / `QUARANTINE_SERVICE`).
16. **Q: Why did Phase 6.6.2 fix `ShadowIntelligenceService` preprocessing?**  
    **A:** Real-world 30-min live Wi-Fi testing (Phase 6.6.1) uncovered a training-to-inference omission where raw inputs bypassed candidate-specific `symlog` + `StandardScaler` manifests (`D3`-vs-`D2` skew). Phase 6.6.2 enforced `inference_preprocessor.py` artifact validation so missing/mismatched preprocessors force clean abstention.
17. **Q: How does `G1_calibrated_baseline` quantify calibration impact?**  
    **A:** Pairing frozen `E2` with its matched `D2` preprocessor + Platt calibration improved `CSE-18 Unseen` ROC-AUC from `0.5781 -> 0.6175` and cut ECE from `0.3884 -> 0.2661`.
18. **Q: Do any neural models beat `Persistence` on raw `k=1` state reconstruction inside CSE-18?**  
    **A:** No—reported honestly in `TRINETRA_ADVANCED_WORLD_MODEL_COMPARISON.csv`, neural models range from `-7.39%` (`G3_cse18_transfer`) to `-31.13%` (`G2_cse18`) vs Persistence on CSE-18 30s bins because sparse coarse 30s transitions preserve piecewise constancy. Hazard heads capture emerging escalation patterns better than raw L1 next-bin deltas.
19. **Q: Are your explainability attributions SHAP?**  
    **A:** Explicitly **no**. We use causal **State Delta Attribution** (and gradient/feature-group decomposition on `||S_hat - S_t||`), never mislabeled as exact Shapley values.
20. **Q: How does Conformal Prediction work in `E1`/`E2`/`G`?**  
    **A:** Split conformal and Adaptive Conformal Inference (ACI) adjust residual quantile bounds over calibration sets (`calib_anc`), empirically reaching `89.6%–90.8%` nominal 90% coverage on validation splits, while selective risk filtering on `G3_ctu13` reduces error rate from `39.81% -> 30.16%` at 50% coverage.
21. **Q: Can `Candidate G` run fast on consumer hardware?**  
    **A:** Yes. On our RTX 3050 6 GB Laptop GPU, `G3_joint_domain_a` uses just `47–60.1 MB` peak VRAM and `24.06 ms` GPU P50 (`11.59 ms` CPU P50).
22. **Q: Does TRINETRA claim zero-day universal attack forecasting?**  
    **A:** Explicitly **NO**. Our verdict states genuine predictive utility on strict seen/known slices (`0.7584` 30s ROC-AUC) while documenting severe unseen generalization decay (`0.5648` / `0.5048`).
23. **Q: How is the 26-model registry protected from silent overwrite?**  
    **A:** `ResearchModelRegistry` (`TRINETRA_RESEARCH_MODEL_REGISTRY.json`) records paths and SHA-256 digests (`9` core protected checkpoints + DB hashes verified before/after every test and acceptance gate).
24. **Q: How do production alerts differ from shadow research displays in the UI?**  
    **A:** Production triggers (`PredictiveTriggerGate` + 6-signal correlation) drive simulated CyberHeal workflow triage, whereas Research tabs (`World Model` tabs & `Analytics & Research`) clearly badge `RESEARCH_ONLY / UNPROMOTED`.

---

## Section C — CyberHeal Multi-Agent System, Guardian & Governance (Q25–Q40)

25. **Q: How many CyberHeal agents and orchestrators exist, and are they deterministic or unconstrained LLMs?**  
    **A:** **15** deterministic backend classes (`11` `BaseAgent` LangGraph workflow nodes + `CommanderAgent`, `DiagnosisAgent`, `ApprovalGate`, `FinalStatusAgent`). Every transition is typed, logged with `input_ref_json`/`output_ref_json` in SQLite, and deterministic without hallucinating OS shell commands.
26. **Q: Can a PlannerAgent, UI click, or human operator bypass the Guardian Safety Engine?**  
    **A:** **No.** `GuardianSafetyEngine` (`Policy v4.2.0`) runs mandatory 19-check gate logic inside `CommanderAgent` AND `LabExecutionAdapter` fails closed if Guardian approval or `SAFE_MODE=True` is missing.
27. **Q: What exact defensive actions can CyberHeal propose?**  
    **A:** Only 5 allowlisted typed actions: `MONITOR_TELEMETRY`, `RATE_LIMIT_IP`, `BLOCK_IP`, `QUARANTINE_SERVICE`, `RESTART_SERVICE`. Arbitrary shell scripts, `netsh`, `iptables`, or raw OS commands trigger `INVALID_PROPOSAL` (`command_injection_guard`).
28. **Q: What happens if a Planner targets `0.0.0.0/0`, `10.0.0.0/8`, or `*`?**  
    **A:** `broad_action_scope` rejects `/0`–`/23` CIDRs, wildcards, and cluster-wide keywords with `INVALID_PROPOSAL` (verified in Scenario `S14`).
29. **Q: How does TRINETRA handle an attack against a `CRITICAL` database or domain controller?**  
    **A:** `protected_asset_check` refuses unrestricted `QUARANTINE_SERVICE`, `RESTART_SERVICE`, and non-human-reviewed `BLOCK_IP` (`PROTECTED_ASSET`), downgrading or routing strictly through human review (`S04`).
30. **Q: How are human approvals secured against race conditions or plan tampering?**  
    **A:** Approvals store a canonical SHA-256 `proposal_hash` (`compute_proposal_hash`). SQLite Compare-And-Swap (`CAS`) transitions ensure one-time execution (`idempotency_key`), hash mismatches fail with `INTEGRITY_FAILURE`, and expired/revoked approvals return `HTTP 410` (`S17`).
31. **Q: What happens if an agent thread hangs beyond its timeout (`ThreadPoolExecutor`)?**  
    **A:** `ExecutionFence` (`execution_fence.py`) invalidates expired epoch tokens before completion and halts incident transition into fail-closed `ESCALATED`. Late background threads cannot mutate finalized DB rows (`S18`).
32. **Q: What happens if the FastAPI server crashes mid-simulation (`SIMULATION_RUNNING`)?**  
    **A:** On startup (`api.main:lifespan`), SQLite restart recovery detects incomplete mid-pipeline states (`INVESTIGATING`..`ROLLBACK_PENDING`), marks stale execution interrupted (`INTERRUPTED_BY_RESTART`), prevents duplicate execution, and validates `audit_events` (`S20`).
33. **Q: How do you verify that remediation actually worked without trusting the executor?**  
    **A:** `PostRemediationVerifier` computes Threat Reduction Ratio (`TRR`, e.g., `0.800` in `DEMO-4` and `0.862` in `DEMO-5`), separates historical traffic, and in `127.0.0.1` Lab mode dispatches external independent HTTP/TCP probes verifying attacker HTTP `403` vs legitimate client `HTTP 200` (`S15`).
34. **Q: What happens if post-action verification fails?**  
    **A:** `VerifierAgent` automatically triggers rollback of the simulated or loopback lab rule (restoring service HTTP `200`) and escalates to human operators (`S19`).
35. **Q: Does CyberHeal execute real host firewall rules (`netsh` / `iptables`)?**  
    **A:** **Never** in v1.0 (`SAFE_MODE=True`). Every execution updates virtual `SafeSimulationEnvironment` or explicit disposable `127.0.0.1` user-space proxies (`host_firewall_modifications = 0`).
36. **Q: How does Reflective Learning (`RLM`) avoid poisoning future decisions with test/debug noise?**  
    **A:** `experience_intelligence.py` tags simulated dataset runs strictly as `HISTORICAL_DATASET`, excludes debug records like `INC-DBG` (`learning_eligible = False`, `DEMO-6`), deduplicates fingerprints, and sets `RLM_AUTONOMOUS_MUTATION_FORBIDDEN=True`.
37. **Q: How is the audit trail protected against silent tampering?**  
    **A:** `cyberheal.db`'s `audit_events` table links every row chronologically via `prev_event_hash -> event_hash = SHA-256(canonical payload)` verified at shutdown (`STOP_TRINETRA.bat`) and in `Reports & Audit` (`chain_valid=True`).
38. **Q: Can an attacker poison incident creation directly via unauthenticated API calls?**  
    **A:** No—`24` sensitive operational mutation routes enforce mandatory operator token verification (`HTTP 401` without `X-TRINETRA-Token` / `Authorization: Bearer`).
39. **Q: How is the WebSocket stream authenticated so browser clients don't leak tokens in logs or unauthenticated frames?**  
    **A:** Clients exchange their operator token via `POST /api/v1/auth/operator-verify` for a **single-use 30-second CSPRNG `ws_ticket`**, keeping zero static secrets hardcoded in JS bundles.
40. **Q: What security fix was applied in Phase 6.9.2 immediately before v1.0 release?**  
    **A:** `GET /api/v1/dashboard/reports/download` (`configs/api/dashboard_routes.py`) was hardened to reject `.trinetra_operator_token`, `artifacts/runtime_logs/`, `.db`, `.pt`, `.joblib`, and `../` traversal, allowing only `.json/.csv/.md/.txt/.pdf/.yaml/.yml`, and `stop_trinetra.ps1` was aligned to check all 8 in-flight states.

---

## Section D — Engineering, Testing, UI & Operational Readiness (Q41–Q52)

41. **Q: Why does SQLite have 12 tables vs 11 application tables?**  
    **A:** There are `11` domain tables (`incidents` through `replay_sessions`) plus `schema_migrations` (`v1`, `v2` indexes), totaling **12** SQLite tables (`PRAGMA integrity_check = ok`).
42. **Q: How do automated `pytest` runs avoid corrupting the 257 operational incidents in `cyberheal.db`?**  
    **A:** `tests/conftest.py` and test/demo runners override `TRINETRA_DB_PATH` (plus JSON stores, RLM, shadow DB, and token path) to temporary directories, keeping `artifacts/incidents/cyberheal.db` bit-identical (`SHA-256: ee647d7e...`).
43. **Q: Why did older reports mention 95 endpoints while Phase 6.9.3 observes 126 HTTP method-path pairs?**  
    **A:** Recursive router introspection across mounted routers (`research_routes`, `shadow_routes`, `dashboard_routes` aliases added in Phases 6.5–6.9.1) yields **126** HTTP method-path pairs (`125` unique HTTP paths) plus `1` WebSocket (`/api/v1/monitor/ws`).
44. **Q: How do you run CTU-13 benchmarks in `pytest` so 0 tests are skipped?**  
    **A:** Export `TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`, which unlocks the 3 `test_phase11b_ctu13_benchmark.py` checks (`0` skips across the full suite).
45. **Q: How is frontend quality verified?**  
    **A:** Clean `npm run build` (`1,619` Vite modules, `0` errors, light theme `#f8fafc`), automated Playwright traversal across all **18/18** modules, **8** World Model tabs, and **11** Incident tabs with **0** console/page/API>=400 errors.
46. **Q: What is the measured end-to-end performance profile?**  
    **A:** Production World Model (`k=1,3,5`) runs in **`49.45 ms` p50**, Guardian 19-check gate runs in **`0.086 ms` p50**, Shadow `G3` CPU runs in **`967.30 ms` p50** detached / `11.59 ms` pure tensor, and full multi-agent response scenarios average **`1,439 ms`**.
47. **Q: What happens if a Windows port (`8000` or `5173`) is already busy at launch?**  
    **A:** `START_TRINETRA.bat -CheckOnly` fails cleanly during preflight diagnostics, and operators can specify custom free ports via `-ApiPort` / `-UiPort`.
48. **Q: How is GPU research training kept from breaking FastAPI runtime dependencies?**  
    **A:** Two completely isolated Python environments: `D:\TRINETRA\TRINETRA-main\.venv` (application/backend runtime, `pip check` exit `0`) vs `D:\TRINETRA\.venv_cuda` (RTX 3050 CUDA training).
49. **Q: Can incidents be exported cleanly for audit handoff?**  
    **A:** Yes—Incident Management supports authenticated `.json`, `.csv`, `.md`, and `.pdf` dossier exports (`200 OK`), and Reports & Audit exposes strictly sandboxed artifact reports.
50. **Q: What is TRINETRA's true single-sentence release verdict?**  
    **A:** **`READY WITH DOCUMENTED LIMITATIONS`**: verified and hardened as a complete local offline SIH research & governance demonstrator under `SAFE_MODE=True`, not yet certified for unsupervised autonomous enterprise blocking.
51. **Q: What would be required before deploying TRINETRA in an enterprise production SOC?**  
    **A:** Multi-tenant OIDC/RBAC + TLS reverse proxy, domain-adapted fine-tuning on enterprise telemetry (resolving cross-day `0.5648` / unseen botnet `0.5048` decay), kernel/eBPF/firewall API integrations gated by canary policies, and distributed immutable audit sinks.
52. **Q: How quickly can a new operator or reviewer validate the entire platform from scratch?**  
    **A:** Run `START_TRINETRA.bat -CheckOnly` (~3s), run isolated `pytest` (~2.5 min with `TRINETRA_CTU13_DIR`), and run `START_TRINETRA.bat` to open all 18 SOC modules locally.
