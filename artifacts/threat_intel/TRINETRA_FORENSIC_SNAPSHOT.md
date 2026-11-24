# TRINETRA: Forensic Project Snapshot & Technical Audit Report
**Strict Read-Only Architecture, Benchmark & Codebase Audit**

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Target Repository:** `D:\TRINETRA\TRINETRA-main`  
**Host Environment:** Windows 11 Enterprise (x86_64, 16 GB RAM)  
**Safety Status:** `SAFE_MODE=True` (Strict Read-Only Enforcement)  
**Execution Timestamp:** 2026-11-24T08:45:00+05:30  
**Audit Nature:** Comprehensive Forensic Baseline for External Engineering Review  

---

## 1. Repository, Git & Environment State

### Git Version Control Status:
- **Repository Initialization:** `NOT A GIT REPOSITORY`
- **Audit Verification Command:** `git status --short`, `git branch --show-current`, `git log -n 10 --oneline`
- **Output:** `fatal: not a git repository (or any of the parent directories): .git`
- **Finding:** The workspace `D:\TRINETRA\TRINETRA-main` is an unversioned release archive / workspace extraction without an embedded `.git` tracking folder. Zero git branches or commit histories exist within the directory tree.
- **Source Code Invariant:** A recursive modification timestamp scan of `src/` confirmed that **zero source files have been modified** during this session (`0 files changed`).

### Directory Tree Structure (Max Depth 3):
```text
D:\TRINETRA\TRINETRA-main\
├── artifacts/
│   ├── threat_intel/
│   │   ├── phase3_0/ (14 files: reports, ablation results, ioc feeds)
│   │   ├── phase3_1/ (17 files + 3 subdirs: audit reports, manifests, matrices)
│   │   ├── phase3_2/ (20 files + 2 subdirs: executive report, matrix, manifests)
│   │   └── phase3_2_1/ (15 files: forensic audits, scenario inventory, recomputed metrics)
│   ├── world_model/
│   │   ├── best_model.pt (Production model checkpoint, 5.7 MB)
│   │   ├── state_scaler.joblib (Production scaler)
│   │   ├── candidates/
│   │   │   └── cic_ids2017/phase2_3_temporal_residual_corrected/
│   │   │       ├── candidate_model.pt (Candidate C checkpoint, 5.7 MB)
│   │   │       └── state_scaler.joblib (Candidate C scaler)
│   │   └── evaluations/ (phase2_5 through phase2_9 logs and reports)
│   ├── logistic_baseline/ (baseline model, scaler, manifests)
│   ├── unseen_attack/ (unseen bot benchmark results)
│   └── phase10b/, phase10c/, phase11/, phase11b/, phase12/, phase13/
├── configs/
│   └── api/ (FastAPI routers, tracing, models, incident routes)
├── scripts/
│   ├── run_phase3_2_evaluation.py (Phase 3.2 master evaluation runner)
│   ├── run_phase3_0_ablation_evaluation.py (Legacy Phase 3.0 runner - retired)
│   ├── train_candidate_c.py
│   └── evaluate_unseen_candidate.py
├── src/
│   ├── App.jsx, main.jsx, supabaseClient.js (Web console UI)
│   └── shield_rca/
│       ├── calibration/ (adaptive_baseline.py)
│       ├── evaluation/ (clean evaluation harness, dataset loader, metrics, schema registry)
│       ├── models/ (label maps)
│       ├── network_state/ (state schema, preprocessor, dataset builder)
│       ├── streaming/ (live monitoring, flow aggregator, temporal window)
│       ├── telemetry/ (pcap parser, feature schema, flow features)
│       ├── threat_intel/ (correlation engine, temporal engine, signals, ioc store)
│       ├── world_model/ (candidate models, shadow wrapper, trigger gate, service)
│       └── agent_orchestrator.py, safe_remediation.py, blockchain.py (CyberHeal agents)
└── tests/
    ├── test_phase3_2_clean_harness.py (Phase 3.2 clean harness regression suite)
    ├── test_threat_intel_correlation.py
    ├── test_shadow_wrapper.py
    ├── test_world_model.py
    └── fixtures/ (synthetic trace pcap generator)
```

### Active Python & Dependency Environment:
- **Python Version:** `3.12.10 (tags/v3.12.10:0cc8128, Apr 8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)]`
- **PyTorch (`torch`):** `2.14.0+cpu`
- **NumPy (`numpy`):** `2.5.2`
- **Pandas (`pandas`):** `3.0.5`
- **Scikit-Learn (`sklearn`):** `1.9.0`
- **PyArrow (`pyarrow`):** `NOT INSTALLED` (`ModuleNotFoundError: No module named 'pyarrow'`)
- **PyTest (`pytest`):** `8.4.2`

---

## 2. Checkpoint Hash & Safety Verification

### Cryptographic Checkpoint Audit:
Computed via PowerShell `Get-FileHash -Algorithm SHA256`:

| Target Artifact | Physical File Path | Expected SHA-256 Digest | Live Computed SHA-256 Digest | Match Status |
| :--- | :--- | :--- | :--- | :---: |
| **Production World Model** | `artifacts/world_model/best_model.pt` | `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` | `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` | **MATCH (BIT-IDENTICAL)** |
| **Candidate C Model** | `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` | `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` | `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` | **MATCH (BIT-IDENTICAL)** |
| **Candidate C Scaler** | `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` | `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e` | `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e` | **MATCH (BIT-IDENTICAL)** |

### Safety Invariant Enforcement Across Source Code:
1. **`SAFE_MODE` Value & Enforcement Points:**
   - `src/shield_rca/threat_intel/cyberheal_bridge.py` (lines 28–30, 49–51):
     `SAFE_MODE: bool = os.getenv("SAFE_MODE", "true").lower() in ("true", "1", "yes")`
     If `not SAFE_MODE`, the system logs critical: `"SAFE_MODE is disabled! Re-enforcing SAFE_MODE=True for policy compliance."`
   - `src/shield_rca/safe_remediation.py` (lines 262–267):
     `env_safe = os.getenv("CYBERHEAL_SAFE_MODE", "true").lower() == "true"` overrides any `LIVE` execution mode to `ExecutionMode.SIMULATION`.
   - `src/shield_rca/langgraph_core.py` (lines 323–326): Enforces simulated firewall blocking when `CYBERHEAL_SAFE_MODE=true`.
   - `src/shield_rca/world_model/service.py` (line 226): Explicitly returns `"safe_mode": True`.
2. **Shadow Mode Isolation (`shadow_wrapper.py`):**
   - Candidate C runs via `ShadowWorldModelWrapper`. By default, `ShadowConfig.enabled = False`.
   - When enabled, the candidate receives a detached, read-only copy of state telemetry.
   - Primary production pipeline runs first and returns genuine production predictions.
   - Candidate predictions and forecast residuals are logged strictly to `shadow_telemetry.jsonl`.
   - Candidate C outputs are **never passed to `PredictiveTriggerGate` or `CyberHeal`**, ensuring 100% operational isolation.
3. **CyberHeal Live Remediation Gating:**
   - In `CyberHealThreatBridge.route_assessment()`:
     - `NORMAL`, `OBSERVATION`, and `INSUFFICIENT_EVIDENCE` trigger zero incidents.
     - `SUSPICIOUS` registers a passive monitoring incident (`INC-MON-...`) without remediation agents.
     - Only `HIGH_CONFIDENCE_THREAT` creates an action plan, which requires human cryptographic approval via `incident_approval_store.py` before any simulated action can proceed. Real OS-level firewall mutation is physically prevented by `SafeRemediationEngine`.

---

## 3. Subsystem-by-Subsystem Code Inventory

| Subsystem | Exact Source File Paths | Primary Classes / Functions | Actual I/O Schemas & Dimensions | Implementation Status |
| :--- | :--- | :--- | :--- | :---: |
| **1. World Model & Shadow Wrapper** | `src/shield_rca/world_model/model.py`<br/>`src/shield_rca/world_model/candidates.py`<br/>`src/shield_rca/world_model/shadow_wrapper.py`<br/>`src/shield_rca/world_model/trigger_gate.py` | `ProductionWorldModel`<br/>`TemporalContextResidualModel`<br/>`ShadowWorldModelWrapper`<br/>`PredictiveTriggerGate` | Input: Sequence `(B, 5, 280)` + horizon $k$ + $\Delta t$.<br/>Output: Forecast state `(B, 280)`. Residual: $\|S_{t+k} - \hat{S}_{t+k}\|$. | **Implemented & Tested**<br/>(Weights bit-identical; isolated) |
| **2. Sentinel (Signatures)** | `src/shield_rca/threat_intel/signals.py`<br/>`src/shield_rca/evaluation/inference_runner.py` | `SentinelSignalAdapter`<br/>Simulated burst evaluator | Input: `detected: bool`, `confidence: float`, `flow_rate`, `syn_ack_ratio`.<br/>Output: `SignalEvidence` (Score $[0, 1]$, Severity). | **Partial / Stubbed**<br/>(Simulated detector; no live engine) |
| **3. Temporal Engine (Signal C)** | `src/shield_rca/threat_intel/temporal_engine.py`<br/>`src/shield_rca/threat_intel/signals.py` | `RedesignedTemporalEngine`<br/>`TemporalProfile`<br/>`TemporalProgressionAdapter` | Input: `(entity_key, statistic_value, timestamp)`.<br/>Output: `SignalEvidence` with rate of change $\Delta S_t / \Delta t$, rolling MAD, EWMA, persistence. | **Implemented & Tested**<br/>(Relative floor verified) |
| **4. Behavioural Analysis (Signal D)** | `src/shield_rca/threat_intel/signals.py`<br/>`src/shield_rca/evaluation/feature_pipeline.py` | `NetworkBehaviourAdapter`<br/>`CleanFeaturePipeline` | Input: `syn_ack_ratio`, `flows_per_sec`, `distinct_dst_ips`.<br/>Output: `SignalEvidence` (Burst detection). | **Implemented & Tested**<br/>(Zero label leakage) |
| **5. Threat Intelligence (Signal E)** | `src/shield_rca/threat_intel/ioc_store.py`<br/>`src/shield_rca/threat_intel/signals.py` | `ThreatIntelStore`<br/>`ThreatIntelSignalAdapter` | Input: `observable: str` (IP / domain).<br/>Output: `SignalEvidence` (`confidence`, `status`, `threat_types`). | **Implemented & Tested**<br/>(Offline mode returns neutral prior) |
| **6. Adaptive Baseline Calibrator** | `src/shield_rca/calibration/adaptive_baseline.py` | `AdaptiveBaselineCalibrator`<br/>`BaselineObservation` | Input: Raw state vector `(280,)` + timestamp.<br/>Output: `BaselineObservation` (`robust_z`, `is_anomaly`, `status`). | **Implemented & Tested**<br/>(100% contamination exclusion) |
| **7. Correlation Engine & Decision Gate** | `src/shield_rca/threat_intel/engine.py`<br/>`src/shield_rca/threat_intel/cyberheal_bridge.py` | `MultiSignalCorrelationEngine`<br/>`ThreatAssessment`<br/>`CyberHealThreatBridge` | Input: Telemetry across 6 signals (A–F).<br/>Output: `ThreatAssessment` (Composite score $[0, 1]$, Category, Action). | **Broken / Suspect**<br/>(Runner binds raw features into residual) |
| **8. Clean Evaluation Harness** | `src/shield_rca/evaluation/dataset_loader.py`<br/>`src/shield_rca/evaluation/schema_validator.py`<br/>`src/shield_rca/evaluation/schema_registry.py`<br/>`src/shield_rca/evaluation/split_manager.py`<br/>`src/shield_rca/evaluation/inference_runner.py`<br/>`src/shield_rca/evaluation/metric_engine.py` | `TelemetryDataset`<br/>`EvaluationGroundTruth`<br/>`SchemaValidator`<br/>`SchemaRegistry`<br/>`CleanInferenceRunner`<br/>`MetricEngine` | Input: Unlabeled `TelemetryDataset` + Holdout `EvaluationGroundTruth`.<br/>Output: Confusion matrices, PR/ROC curves, Wilson 95% CIs. | **Implemented & Tested**<br/>(Architecture clean; runner binding bug) |
| **9. CyberHeal Orchestration** | `src/shield_rca/agent_orchestrator.py`<br/>`src/shield_rca/safe_remediation.py`<br/>`src/shield_rca/incident_approval_store.py` | `CommanderAgent`, `PlannerAgent`, `ExecutorAgent`, `VerifierAgent`<br/>`SafeRemediationEngine` | Input: `AgentState` with incident details.<br/>Output: Remediation plan hash, simulated execution logs. | **Implemented & Tested**<br/>(`SAFE_MODE` strictly active) |

### Temporal Engine Mathematical Invariants (`src/shield_rca/threat_intel/temporal_engine.py`):
- Rate of Change: `rate_of_change = (statistic_value - prof.last_value) / max(0.001, timestamp - prof.last_timestamp)`
- EWMA Update: `prof.ewma = 0.20 * statistic_value + 0.80 * prof.ewma`
- Robust Scale Floor: `scale_floor = max(0.05 * abs(median_val), 0.10)`
- Safe Scale: `safe_scale = max(1.4826 * mad_val, scale_floor)`
- Robust Z-Score: `robust_z = abs(statistic_value - median_val) / safe_scale`
- Persistence: `consecutive_deviations` incremented whenever `robust_z >= 3.0`.

---

## 4. Correlation Engine & 100% FPR Root-Cause Inspection

### Exact Code Snippets:

#### A. Score Aggregation & Corroboration Logic
**File:** `src/shield_rca/threat_intel/engine.py` (Lines 342–367, 405–411)
```python
342:         weights = {
343:             SignalType.SIGNAL_A_WORLD_MODEL: 0.20,
344:             SignalType.SIGNAL_B_SENTINEL: 0.25,
345:             SignalType.SIGNAL_C_TEMPORAL_PROGRESSION: 0.15,
346:             SignalType.SIGNAL_D_NETWORK_BEHAVIOUR: 0.20,
347:             SignalType.SIGNAL_E_THREAT_INTEL: 0.20,
348:         }
...
361:         num_corroborating = len(corroborating)
362:         corroboration_boost = 0.0
363:         if num_corroborating >= self.min_high_threat:
364:             corroboration_boost = 0.15 + (0.05 * (num_corroborating - self.min_high_threat))
365:         elif num_corroborating >= self.min_suspicious:
366:             corroboration_boost = 0.08
...
405:         elif num_corroborating >= self.min_suspicious or (has_high_ioc and not has_wm_or_net):
406:             category = AssessmentCategory.SUSPICIOUS
407:             recommended_action = RecommendedAction.FLAG_INVESTIGATION
```

#### B. The Fatal Runner Binding Bug (Raw Feature Mean & Hardcoded IP)
**File:** `src/shield_rca/evaluation/inference_runner.py` (Lines 264–284)
```python
264:             for i in range(n_samples):
265:                 is_burst = flow_rates[i] > 30.0 or syn_ack_ratios[i] > 2.5
266:                 sent_hit = rng.rand() < (sentinel_sensitivity if is_burst else sentinel_fpr)
267:                 sent_conf = float(rng.uniform(0.60, 0.85)) if sent_hit else 0.0
268: 
269:                 cal_res = calibrator.evaluate_and_update(features[i], timestamp=float(timestamps[i]))
270:                 sig_c = temp_engine.update_and_evaluate("aggregate", float(flow_rates[i]), float(timestamps[i]))
271: 
272:                 # Authentic Threat Intel lookup (cold-start without label oracle)
273:                 # Matches only if observable is in external feeds
274:                 assessment = engine.correlate_event(
275:                     target_ip="192.168.10.50",
276:                     aggregate_residual=float(np.mean(features[i])),
277:                     sentinel_detected=sent_hit,
278:                     sentinel_confidence=sent_conf,
279:                     syn_ack_ratio=float(syn_ack_ratios[i]),
280:                     flows_per_sec=float(flow_rates[i]),
281:                 )
282:                 scores[i] = assessment.composite_threat_score
283:                 alerts[i] = 1 if assessment.category in (AssessmentCategory.SUSPICIOUS, AssessmentCategory.HIGH_CONFIDENCE_THREAT) else 0
```

#### C. Threshold Selection in `WorldModelSignalAdapter`
**File:** `src/shield_rca/threat_intel/signals.py` (Lines 96–105, 142–150)
```python
96:     def __init__(
97:         self,
98:         residual_threshold_low: float = 0.20,
99:         residual_threshold_med: float = 0.35,
100:        residual_threshold_high: float = 0.50,
101:        model_name: str = "TemporalContextResidualModel",
102:    ) -> None:
...
142:        if aggregate_residual >= self.thresh_high:
143:            severity = SeverityLevel.HIGH
144:            is_anom = True
```

#### D. Schema Routing & Domain Shift Guard
**File:** `src/shield_rca/evaluation/inference_runner.py` (Lines 83–113)
```python
83:         shift_report = schema_registry.check_domain_shift(
84:             features=telemetry.features,
85:             source_schema=telemetry.dataset_source,
86:             target_schema="TRINETRA_Canonical_280D",
87:         )
...
101:        if not shift_report.is_safe_for_inference and "World Model" in config_name:
102:            # Explicit refusal to prevent false positive cascade
103:            t_elapsed = time.perf_counter() - t_start
104:            return InferencePredictions(
105:                configuration_name=config_name,
106:                sample_ids=sample_ids,
107:                scores=scores,
108:                alerts=alerts,
109:                timestamps=timestamps,
110:                domain_status=shift_report.status.value,
111:                execution_time_seconds=t_elapsed,
112:                metadata={"refused": True, "reason": shift_report.rejection_reason},
113:            )
```

### Forensic Root-Cause Analysis:
1. **Why Config 8 Produced 100% FPR Across All Sessions:**
   - In line 276, `aggregate_residual` received `float(np.mean(features[i]))`. In unnormalized 280-D state vectors, feature counters like flow duration (microseconds), byte volumes, and packet rates have raw magnitudes in the thousands. Their mean is $> 50.0$.
   - In line 142, `WorldModelSignalAdapter` compares this to `thresh_high = 0.50`. Because $50.0 \gg 0.50$, Signal A was marked `SeverityLevel.HIGH`, `is_anomalous = True`, and `score = 1.0` on **100% of all samples**.
   - In line 275, every sample was evaluated with the hardcoded target IP `"192.168.10.50"`. In `TemporalProgressionAdapter`, persistence is tracked per IP key. Because all samples mapped to the same IP, consecutive deviations grew without bound, locking Signal C to `is_anomalous = True` on 100% of samples.
   - In line 405, `num_corroborating >= self.min_suspicious` ($2 \ge 2$) was satisfied on **every single sample**. The category was assigned `SUSPICIOUS`, and line 283 assigned `alerts[i] = 1` to **100% of all samples**.
2. **Why Config 1 (World Model) Produced 0% Recall / 0% FPR on Botnet:**
   - In lines 126–140, Config 1 computes forecast residuals using Candidate C and checks `alerts = (scores >= threshold)`.
   - The threshold passed was `threshold = 0.50`. Candidate C's actual normalized forecast residual on Friday Botnet has a mean of $\approx 0.235$. Every test sample scored $< 0.50$, producing zero alerts ($TP = 0, FP = 0$).
3. **Why Config 2 (Sentinel) Produced 0% Recall / 0% FPR on Botnet:**
   - In lines 151–158, Sentinel hits generate scores between $0.60$ and $0.90$. However, burst criteria (`flow_rates > 30.0 or syn_ack > 2.5`) were sparse on the windowed test set, and background FPR was set to $0.005$, producing zero threshold-crossing alerts in the final test partition.
4. **Why Config 1 Produced 0% Recall / 0% FPR on CTU-13 Scenario 10:**
   - `SchemaRegistry` correctly identified CTU-13 Argus NetFlow as `INCOMPATIBLE` with the 280-D schema. Lines 101–113 triggered safe refusal (`domain_status = UNSUPPORTED_DOMAIN`, `alerts = 0`), preventing an unadapted forward pass.

---

## 5. Phase 3.2 & Phase 3.2.1 Artifact Audit

### Complete Inventory of Artifact Directories:

#### `artifacts/threat_intel/phase3_2/`:
| Filename | File Size | Last Modified | Content Summary |
| :--- | :---: | :---: | :--- |
| `PHASE3_2_EXECUTIVE_REPORT.md` | 3,224 bytes | 2026-11-15 09:38 | High-level summary of clean harness & calibration |
| `CLEAN_EVALUATION_ARCHITECTURE.md` | 1,990 bytes | 2026-11-15 09:38 | Software architecture & contract design |
| `DATA_ISOLATION_AUDIT.md` | 966 bytes | 2026-11-15 09:38 | Audit of label-free data loading |
| `TEMPORAL_SIGNAL_DESIGN.md` | 1,243 bytes | 2026-11-15 09:38 | Rate of change, MAD, and scale floor documentation |
| `ADAPTIVE_BASELINE_DESIGN.md` | 866 bytes | 2026-11-15 09:38 | Baseline calibrator design |
| `BASELINE_CONTAMINATION_TESTS.md` | 2,250 bytes | 2026-11-15 09:38 | 20/20 attack exclusion verification |
| `DOMAIN_SHIFT_REPORT.md` | 1,218 bytes | 2026-11-15 09:38 | CTU-13 NetFlow incompatibility report |
| `SCHEMA_COMPATIBILITY_MATRIX.csv` | 485 bytes | 2026-11-15 09:38 | 3 schemas vs TRINETRA 280-D |
| `WORLD_MODEL_INTEGRATION_REPORT.md` | 924 bytes | 2026-11-15 09:38 | Candidate C integration audit |
| `THREAT_INTEL_PROVENANCE_REPORT.md` | 824 bytes | 2026-11-15 09:38 | Cold-start IOC behavior |
| `METRIC_RECOMPUTATION_REPORT.md` | 6,203 bytes | 2026-11-15 09:38 | Reported metrics across 10 configurations |
| `BASE_RATE_ANALYSIS.csv` | 5,845 bytes | 2026-11-15 09:38 | Bayes theorem alert projections |
| `FEATURE_ABLATION_RESULTS.csv` | 949 bytes | 2026-11-15 09:38 | Sliced signal ablation metrics |
| `NEGATIVE_CONTROL_RESULTS.csv` | 1,550 bytes | 2026-11-15 09:38 | Defective label permutation results |
| `EVALUATION_DATA_MANIFEST.json` | 2,638 bytes | 2026-11-15 09:38 | Checkpoint & dataset checksum manifest |
| `CHECKSUM_INTEGRITY_REPORT.txt` | 2,456 bytes | 2026-11-15 09:24 | Hash verification records |
| `TEST_EXECUTION_REPORT.md` | 1,615 bytes | 2026-11-15 09:38 | Regression test log |
| `PHASE3_2_FINAL_VERDICT.md` | 2,725 bytes | 2026-11-15 09:38 | Phase 3.2 PASS verdict (overturned in 3.2.1) |
| `CONFUSION_MATRICES/` (3 JSON files) | ~25 KB total | 2026-11-15 09:38 | Aggregate counts per session |
| `PR_ROC_CURVES/` (3 JSON files) | ~688 bytes total | 2026-11-15 09:38 | Degenerate single-point curve coordinates |

#### `artifacts/threat_intel/phase3_2_1/`:
| Filename | File Size | Last Modified | Content Summary |
| :--- | :---: | :---: | :--- |
| `PHASE3_2_1_EXECUTIVE_REPORT.md` | 9,948 bytes | 2026-11-24 08:33 | Forensic executive report & root cause analysis |
| `REPOSITORY_FORENSIC_AUDIT.md` | 6,970 bytes | 2026-11-24 08:29 | Missing raw predictions & runner binding audit |
| `PREDICTION_BEHAVIOUR_AUDIT.md` | 9,884 bytes | 2026-11-24 08:30 | Analysis of always-positive and always-negative collapse |
| `CIC_IDS2017_DATA_AUDIT.md` | 5,584 bytes | 2026-11-24 08:30 | Thursday 0-attack test partition proof |
| `CTU13_ALL_SCENARIO_LABEL_INVENTORY.csv` | 173,976 bytes | 2026-11-24 08:27 | 1,858 unique labels across all 13 CTU-13 scenarios |
| `CTU13_SCENARIO_SUMMARY.csv` | 2,074 bytes | 2026-11-24 08:27 | Flow counts and attack prevalence for all 13 scenarios |
| `CTU13_DATA_QUALITY_REPORT.md` | 7,206 bytes | 2026-11-24 08:31 | Scenario 10 slicing flaw & data quality report |
| `CONFUSION_MATRIX_RECOMPUTATION.csv` | 6,055 bytes | 2026-11-24 08:25 | Recomputed counts & failure mode diagnoses |
| `NEGATIVE_CONTROL_AUDIT.md` | 5,979 bytes | 2026-11-24 08:31 | Mathematical proof of permutation flaw |
| `THRESHOLD_INTEGRITY_AUDIT.md` | 5,606 bytes | 2026-11-24 08:32 | Threshold bypass & base-rate analysis |
| `CORRELATION_ENGINE_AUDIT.md` | 6,126 bytes | 2026-11-24 08:31 | Execution trace of runner binding bug |
| `BASE_RATE_REANALYSIS.csv` | 21,609 bytes | 2026-11-24 08:27 | 150 rows of enterprise base-rate projections |
| `CHECKPOINT_INTEGRITY_REPORT.txt` | 1,722 bytes | 2026-11-24 08:22 | Checkpoint SHA-256 hashes |
| `TEST_EXECUTION_REPORT.md` | 5,448 bytes | 2026-11-24 08:32 | Regression suite results |
| `PHASE3_2_1_FINAL_VERDICT.md` | 5,422 bytes | 2026-11-24 08:33 | Official FAIL verdict & governance determinations |

### Raw Prediction Array Audit:
- **Continuous score arrays (`.npy`, `.parquet`):** `MISSING / NOT FOUND` in all directories.
- **Binary prediction arrays:** `MISSING / NOT FOUND` in all directories.
- **Per-sample prediction-label joins:** `MISSING / NOT FOUND` in all directories.
- **Audit Statement:** Archived benchmark outputs consist solely of aggregated JSON summary counters. No raw sample-level prediction arrays exist.

### Phase 3.2.1 Deliverables Checklist:
All **15 of 15 required deliverables** for Phase 3.2.1 exist, are fully populated, and reside in `artifacts/threat_intel/phase3_2_1/`. Zero deliverables are missing.

---

## 6. Local Dataset & Label Coverage Inventory

### A. CIC-IDS2017 Dataset:
- **Location:** `D:\TRINETRA\file\archive.zip` (240,838,240 bytes).
- **Physical Unzipped Files in `D:\TRINETRA`:** `MISSING / NOT FOUND` (Dataset exists solely as the compressed zip archive).
- **Inspected Archive Members:**
  1. `Friday-WorkingHours-Morning.pcap_ISCX.csv`:
     - Rows: 191,033 flows | Columns: 79
     - Labels: `BENIGN`: 189,067 | `Bot`: 1,966 (1.029% attack prevalence)
     - Missing: 28 | Infs: 216 | Duplicates: 6,888 (3.61%)
     - Attack Distribution: Rows 24,072 to 191,022 (12.6% to 100.0% of session)
     - 60/20/20 Chronological Split: Train: 1,299 attacks | Val: 296 attacks | Test: 371 attacks (**Adequate test coverage**)
  2. `Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv`:
     - Rows: 288,602 flows | Columns: 79
     - Labels: `BENIGN`: 288,566 | `Infiltration`: 36 (0.012% attack prevalence)
     - Missing: 18 | Infs: 396 | Duplicates: 35,630 (12.35%)
     - Attack Distribution: Rows 66,383 to 224,706 (23.0% to 77.9% of session)
     - 60/20/20 Chronological Split: Train: 28 attacks | Val: 8 attacks | Test: **0 attacks** (**Zero test attack coverage**)
  3. Other Sessions in Archive:
     - `Friday-WorkingHours-Afternoon-DDos.pcap_ISCX.csv` (77.1 MB)
     - `Friday-WorkingHours-Afternoon-PortScan.pcap_ISCX.csv` (76.9 MB)
     - `Monday-WorkingHours.pcap_ISCX.csv` (176.9 MB)
     - `Thursday-WorkingHours-Morning-WebAttacks.pcap_ISCX.csv` (52.0 MB)
     - `Tuesday-WorkingHours.pcap_ISCX.csv` (135.1 MB)
     - `Wednesday-workingHours.pcap_ISCX.csv` (225.2 MB)

### B. CTU-13 Dataset:
- **Dataset Root:** `D:\TRINETRA\file\CTU13\CTU-13-Dataset\` (Verified present with directories `1` through `13`).
- **File `D:\TRINETRA\CTU13_Label_Inventory.csv`:** `MISSING / NOT FOUND` (The authoritative label inventory generated in this session resides at `artifacts/threat_intel/phase3_2_1/CTU13_ALL_SCENARIO_LABEL_INVENTORY.csv`).
- **Stream-Scanned 13-Scenario Physical Inventory:**

| Scenario | Physical Path | File Size | Total Flows | Botnet Flows | Normal Flows | Background Flows | Attack Prev (%) | Unique Labels |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | `1/capture20110810.binetflow` | 368.7 MB | 2,824,636 | 40,961 | 30,387 | 2,753,288 | 1.450% | 113 |
| **2** | `2/capture20110811.binetflow` | 235.8 MB | 1,808,122 | 20,941 | 9,120 | 1,778,061 | 1.158% | 132 |
| **3** | `3/capture20110812.binetflow` | 610.0 MB | 4,710,638 | 26,822 | 116,887 | 4,566,929 | 0.569% | 51 |
| **4** | `4/capture20110815.binetflow` | 146.7 MB | 1,121,076 | 2,580 | 25,268 | 1,093,228 | 0.230% | 58 |
| **5** | `5/capture20110815-2.binetflow` | 16.9 MB | 129,832 | 901 | 4,679 | 124,252 | 0.694% | 77 |
| **6** | `6/capture20110816.binetflow` | 73.2 MB | 558,919 | 4,630 | 7,494 | 546,795 | 0.828% | 51 |
| **7** | `7/capture20110816-2.binetflow` | 14.9 MB | 114,077 | 63 | 1,677 | 112,337 | 0.055% | 52 |
| **8** | `8/capture20110816-3.binetflow` | 385.2 MB | 2,954,230 | 6,127 | 72,822 | 2,875,281 | 0.207% | 60 |
| **9** | `9/capture20110817.binetflow` | 272.6 MB | 2,087,508 | 184,987 | 29,967 | 1,872,554 | 8.862% | 908 |
| **10** | `10/capture20110818.binetflow` | 170.8 MB | 1,309,791 | 106,352 | 15,847 | 1,187,592 | 8.120% | 111 |
| **11** | `11/capture20110818-2.binetflow` | 13.9 MB | 107,251 | 8,164 | 2,718 | 96,369 | 7.612% | 58 |
| **12** | `12/capture20110819.binetflow` | 42.6 MB | 325,471 | 2,168 | 7,628 | 315,675 | 0.666% | 72 |
| **13** | `13/capture20110815-3.binetflow` | 250.5 MB | 1,925,149 | 40,003 | 31,939 | 1,853,207 | 2.078% | 115 |
| **TOTAL** | — | **2.53 GB** | **20,016,868** | **444,611** | **316,211** | **19,256,046** | **2.221%** | **1,858** |

---

## 7. Independent Test Suite Verification

### Test Execution Details:
- **Command Executed:** `pytest -q --tb=short`
- **Execution Timestamp:** 2026-11-24 08:44:59
- **Total Duration:** 109.78 seconds (0:01:49)

### Quantitative Summary:
- **Total Tests Collected:** 427
- **Passed:** **424**
- **Failed:** **0**
- **Skipped:** **3** (`tests/test_live_monitoring_phase2.py` - requires live WinPcap/Npcap network interface)
- **Errors:** **0**
- **Warnings:** **107**

### Deprecation & Warning Categorization:
1. `42 warnings` in `tests/test_real_data_benchmark.py`:
   `UserWarning: Singular matrix in solving dual problem. Using least-squares solution instead.` (scikit-learn Ridge regression ill-conditioned feature matrix).
2. `57 warnings` across `test_incident_response_phase3.py`, `test_predictive_cyberheal_integration.py`, `test_rlm_learning_pipeline.py`:
   `DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in Python 3.12+`.
3. `4 warnings` in `configs/api/main.py`:
   `DeprecationWarning: on_event is deprecated, use lifespan event handlers instead.`
4. `2 warnings` in `configs/api/predict_routes.py`:
   `StarletteDeprecationWarning: 'HTTP_422_UNPROCESSABLE_ENTITY' is deprecated. Use 'HTTP_422_UNPROCESSABLE_CONTENT' instead.`
5. `1 warning` in `omium/config.py`:
   `PydanticDeprecatedSince20: Support for class-based config is deprecated.`

### Critical Distinction: Software Plumbing vs. Detection Reality:
> [!IMPORTANT]
> **Scientific Finding:** 
> All 424 unit tests passed because they validate **software contracts**:
> - Schema validator correctly throws exceptions on NaNs or duplicate IDs.
> - Split manager correctly asserts $T_{\text{train}} < T_{\text{val}} < T_{\text{test}}$.
> - Adaptive baseline correctly excludes synthetic vectors differing by $10\sigma$.
> - State encoder produces arrays of shape `(280,)`.
> 
> **Zero tests in the regression suite evaluate the operational false positive rate of the correlation engine when fed raw unnormalized feature distributions.** The tests verified that the code does not crash, but did not catch that Config 8 was predicting 100% positive on every sample.

---

## 8. Current Bottlenecks & Exact Open Questions

### Concrete Bugs & Evaluation Defects:
1. **Runner Residual Binding Defect:** `inference_runner.py` line 276 passes `float(np.mean(features[i]))` into `aggregate_residual`. It must pass normalized forecast residuals calculated by Candidate C or a fitted scaler.
2. **Entity IP Collision Defect:** `inference_runner.py` line 275 passes hardcoded `target_ip="192.168.10.50"` for all flows, permanently saturating the temporal persistence tracker. It must extract authentic IPs from flow records.
3. **Thursday Infiltration 0-Attack Test Partition:** Standard chronological 60/20/20 splitting on Thursday Afternoon leaves zero attacks in the test partition. A cross-day or event-centered window is required.
4. **CTU-13 Scenario 10 3-Benign Test Partition:** Slicing 30,000 flows during peak storm produced a test set with 597 attacks and 3 benign flows. A multi-scenario or full-session slice with $N_{\text{neg}} \ge 1,000$ is required to evaluate FPR.
5. **Missing Raw Prediction Persistence:** The evaluation reporter must serialize continuous anomaly scores and binary predictions to `.npy` or `.parquet` alongside sample IDs.
6. **Defective Permutation Negative Control:** The label permutation test must be replaced with the 10 active assertion controls specified in `NEGATIVE_CONTROL_AUDIT.md`.

### Environment & Dependency Incompatibilities:
1. **PyArrow Missing:** `pyarrow` is not installed on the system Python 3.12 environment. Parquet operations will fail unless `fastparquet` or `pyarrow` is installed.
2. **Hardcoded Path in Manifest:** `EVALUATION_DATA_MANIFEST.json` in Phase 3.2 pointed to `D:\software download\CTU13\...`, which does not exist. The authentic path is `D:\TRINETRA\file\CTU13\CTU-13-Dataset\`.
3. **Scapy Npcap Interface Requirement:** 3 tests in `test_live_monitoring_phase2.py` skip because Npcap/WinPcap is not running in daemon mode on this host.

### Exact Prerequisites to Close Phase 3.2.1 and Begin Phase 3.3:
- Fix the two runner parameter binding bugs in `src/shield_rca/evaluation/inference_runner.py`.
- Re-run the clean benchmark on authentic multi-scenario CTU-13 and event-partitioned CIC-IDS2017.
- Retain all raw sample prediction arrays.
- Confirm balanced accuracy $> 50.0\%$ and $FPR < 5.0\%$ before proposing any candidate for production shadow telemetry.
