# TRINETRA Phase 6.6.2 — Root Cause & Corrective Implementation Report

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System (SIH26153)  
**Phase:** 6.6.2 — World Model Live Intelligence Correction, Preprocessing Alignment, Domain Reliability and Inference Optimization  
**Status:** Complete (Offline & Isolated Validation Verified; Fresh Live Capture Held Pending User Authorization)  
**Safety State:** `SAFE_MODE=True`, Zero Model Retraining, Zero Promotion, All 9 Protected Artifact SHA-256 Hashes Verified Intact

---

## 1. Preserved Phase 6.6.1 Baseline

Prior to modifications, the Phase 6.6.1 30-minute authorized passive Wi-Fi session (`MON-6C84784925`, `1,801.21 s`, `100,911` packets, `7,495` completed flows, `7,478` temporal 280-D states) recorded:

- **Production World Model (`best_model.pt`):** risk mean `0.088967`, unchanged across `SAFE_MODE=True`.
- **Shadow Intelligence (Before Fix):** `4,315` stored rows (`3,163` shed, `57.7%` queue coverage), `curr_prob_mean = 0.9328`, `curr_prob_max = 0.9818`, `4,139 / 4,315` (`95.92%`) `High-risk warning`, `abstention_fraction = 0.0257`, sequential latency `p50 = 27.894 ms`, `p95 = 75.9896 ms`, `p99 = 248.2926 ms`.

---

## 2. Verified Root Causes & Architectural Fixes

### 2.1 Training-to-Inference Preprocessing Omission
- **Root Cause:** `ShadowIntelligenceService.evaluate_sync` passed raw un-transformed 280-D states (containing magnitudes up to `1.36e18`) directly into models trained with `ResearchFeaturePreprocessorV2` (`symlog` + train-only `StandardScaler` + constant-feature masking + `[-12, 12]` z-clipping), saturating sigmoid heads near `0.93–0.98` and collapsing discrimination (`CIC-IDS2017 test_anc` raw `ROC-AUC = 0.5599`, `FPR@0.60 = 0.872`).
- **Correction:** Implemented `CandidateInferencePreprocessor` and `ModelPreprocessingContract` in `src/shield_rca/world_model/inference_preprocessor.py`. Every candidate loads its exact serialized artifact (`preprocessor_v2.json` or `state_scaler.joblib`), verifies schema dimension and feature order (`FeatureOrderError`), enforces single-application (`DoubleTransformationError`), disables runtime scaler refitting, enforces constant masks, and abstains cleanly (`EVALUATION_REJECTED`) when an artifact is missing (e.g., `Stat_HistGBDT_Baselines`, 560-D).
- **Measured Impact (`CIC-IDS2017 test_anc`, n=500):** `ROC-AUC` increased from `0.5599` to `0.7851`, `PR-AUC` from `0.5791` to `0.8137`, `Brier` improved from `0.4327` to `0.2113`, `10-bin ECE` dropped from `0.423253` to `0.146969`, and `FPR@0.60` dropped from `0.872` to `0.044`.

### 2.2 Micro-Duration Flow Rate Instability
- **Root Cause:** `_EPS = 1e-9` microseconds divided by `1e6` yielded `1e-15 s` denominators on single-packet or sub-microsecond flows, amplifying `flow_bytes_s` and `flow_pkts_s` to `1.36e18`–`1.42e18`.
- **Correction:** Added `MIN_STABLE_FLOW_DURATION_US = 1.0` (`MIN_STABLE_FLOW_DURATION_S = 1e-6`) and `stabilize_flow_feature_dict` in `src/shield_rca/telemetry/flow_features.py`, wired exclusively onto `CompletedFlow.experimental_vector` and `NetworkState.experimental_state_vector` without altering Production `canonical_vector` / `state_vector` (`production_output_invariance_max_diff = 0.0`).

### 2.3 Circular Statistical Baseline Aliased to Neural Probability
- **Root Cause:** `ShadowIntelligenceService` set `stat_p = curr_prob`, echoing neural saturation into `statistical_anomaly_prob` and masking out-of-distribution disagreement.
- **Correction:** Implemented `IndependentStatisticalMonitor` in `src/shield_rca/world_model/statistical_baseline.py` using per-session causal EWMA + robust MAD z-scores (`is_calibrated_probability = False`). On 811 live consumer Wi-Fi states from `MON-6C84784925`, mean `statistical_anomaly_score = 0.5412`, mean `curr_prob = 0.4617` (down from `0.9328`), and `model_disagreement_mean = 0.2335`.

### 2.4 IPv4/IPv6 Domain Shift, OOD Gates & Uncalibrated Confidence Overriding Domain Failure
- **Root Cause:** Consumer Wi-Fi traffic contains substantial IPv6/QUIC/NAT64 and burst UDP traffic (`domain_shift_diagnostics`) outside CIC-IDS2017 TCP/IPv4 training envelopes.
- **Correction:** Implemented `DomainCompatibilityAssessor` in `src/shield_rca/world_model/domain_compatibility.py` classifying each window into `COMPATIBLE`, `SHIFTED_COMPATIBLE`, `OOD_DOMAIN_SHIFT`, or `UNSUPPORTED_DOMAIN` and blocking high neural confidence from overriding OOD/missing-timestamp constraints. Across 811 live Wi-Fi states, `671` (`82.74%`) cleanly abstained (`Insufficient evidence`), `High-risk warning` dropped from `95.92%` (`4,139 / 4,315`) to `0.37%` (`3 / 811`), and `100%` of missing-timestamp live multi-horizon hazards returned `None`.

### 2.5 Sequential Shadow Queue Drops & Slow Single-Row SQLite Writes
- **Root Cause:** Per-window synchronous PyTorch/NumPy execution (`microbatch_size=1`) plus single-row SQLite commits caused `3,163` dropped windows (`57.7%` coverage) in Phase 6.6.1.
- **Correction:** Upgraded `ShadowIntelligenceService` (`microbatch_size=32`) with batched preprocessing, batched `E1`/`F3_MoE` tensor forwards, and transactional SQLite `record_predictions_batch` in `ShadowTelemetryStore`. Under a 1,500-window burst replay, `microbatch=32` achieved `100.0%` coverage (`0` drops), `129.76 states/s` (versus `14.2 states/s` and `20.17%` coverage at `mb=1`), and `4.1282 ms` per-state p50 latency (versus `51.237 ms`).

### 2.6 Environment-Specific CTU-13 Discovery Failures & Topology Over-Crowding
- **Correction:** Added `D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset` external fallback inside `src/shield_rca/config_paths.py` (`get_ctu13_dir()`), restoring `11/11` CTU-13 benchmark tests to `PASSED` (`0 skipped`). Updated `NetworkTopologyPage.jsx` with `ALL | IPv4 | IPv6` filters, `All labels` toggle, and adaptive node sizing for dense graphs.

---

## 3. Honest Cross-Dataset Limitations Preserved

- On labeled `CSE-CIC-IDS2018 unseen_test_anc` (`n=400`), applying CIC-IDS2017-trained `E1_cic17_fusion` with fixed `preprocessor_v2.json` improved ranking (`ROC-AUC` `0.6127 -> 0.6660`, `PR-AUC` `0.5910 -> 0.6803`) while reducing predicted probability magnitudes (`mean_prob = 0.2686`), causing `recall_at_0_60 = 0.0` (`fpr_at_0_60 = 0.0`, `Brier` `0.2500 -> 0.2907`, `10-bin ECE` `0.129461 -> 0.231411`). Domain-specific thresholds/calibration across CIC-IDS2017 -> CSE-CIC-IDS2018 remain an open research constraint documented without post-hoc test-set retuning.
- The 811 Wi-Fi comparison uses recorded unlabeled consumer traffic (`MON-6C84784925`) as a diagnostic shift check, not an independent labeled attack benchmark.
