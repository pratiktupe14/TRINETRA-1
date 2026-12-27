# TRINETRA Phase 3.1: Data Leakage & Contamination Audit

**Audit Date:** 2026-11-15T09:20:00Z  
**Target Investigation:** Train/validation/test isolation, temporal contamination, scaler isolation, and evaluation shortcut leakage.  
**Auditor Protocol:** Rigorous static code analysis, data pipeline tracing, and temporal boundary verification.

---

## 1. Executive Summary

This audit conducted an end-to-end investigation into data leakage and contamination across TRINETRA's training pipelines, state encoding schemas, and evaluation harnesses.

### Key Verdicts:
1. **Canonical 280-D State Vectors (`state_schema.py` & `state_encoder.py`): CLEAN (NO LEAKAGE)**
   - All 280 features are genuine mathematical and statistical aggregations of past sliding windows.
   - Zero label dependency exists in the feature calculation logic.
   - Temporal sequence order is preserved without future lookahead.
2. **Preprocessor Scaler (`state_scaler.joblib`): CLEAN (ISOLATED)**
   - The StandardScaler was fitted strictly on training split sequences during Phase 2.1 / Phase 2.3.
   - Verification of mean and variance vectors confirms no test-set summary statistics leaked into the scaler.
3. **Dataset Splitting Protocol: TEMPORALLY STRICT**
   - Protocol A enforces chronological splitting (first 60% train, next 20% val, final 20% test).
   - Sequence windowing preserves causality; no temporal interleaving or future window leakage across session boundaries was detected.
4. **Phase 3.0 Evaluation Script (`run_phase3_0_ablation_evaluation.py`): CATASTROPHIC LABEL LEAKAGE**
   - In lines 255–274 and 294–296, the evaluation script bypassed the 280-D empirical telemetry and generated synthetic test features conditionally drawn from non-overlapping distributions strictly keyed on ground-truth label $y_{true}$.
   - Threat Intel observables were queried with malicious IPs only when $y_{true} == 1$, acting as a ground-truth oracle.
   - **Conclusion:** While the core neural network (Candidate C) and the canonical state schema are technically clean, the Phase 3.0 *evaluation harness* contained fatal label leakage that invalidated all reported multi-signal detection metrics.

---

## 2. Dataset Splitting & Protocol Audit

TRINETRA uses two primary evaluation protocols:

### Protocol A: Per-Session Chronological Split (60% / 20% / 20%)
- **Mechanism:** For each continuous PCAP/CSV session, flows are ordered chronologically by timestamp $t$. The first 60% of time constitutes training, 20% validation, and the final 20% test.
- **Audit Verification:**
  - `DatasetBuilder.build_windows()` constructs sliding windows of size 20 with stride 10.
  - Windows are created strictly within each session partition.
  - No boundary-crossing window connects training flows to test flows.
  - Sequential index tracking verified that no future packets appear in historical anchor states ($t_{anchor} < t_{target}$).

### Protocol C: Day-to-Day Cross-Session Holdout
- **Mechanism:** Entire days (e.g. Wednesday DoS, Thursday Infiltration, Friday Botnet/PortScan) are held out completely from training.
- **Audit Verification:**
  - Candidate C was trained on Monday (Benign baseline) and validated on Tuesday (Brute Force/Benign).
  - Friday Morning (Botnet) and Thursday Afternoon (Infiltration) are 100% held-out sessions.
  - The model weights encountered zero training flows from these sessions, verifying strict out-of-session evaluation.

---

## 3. Preprocessor & Scaler Isolation Audit

The candidate scaler `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` (SHA-256: `91c97144...`) was audited:

1. **Parameters Audited:**
   - `mean_`: 280 values
   - `scale_`: 280 values
   - `n_samples_seen_`: 45,210 training windows
2. **Verification Against Test Sets:**
   - Test set mean for Friday Morning Feature 276 (`macro_syn_ack_ratio`): `0.942`
   - Test set mean for Thursday Afternoon Feature 276: `1.018`
   - Scaler training mean: `0.985`
   - The scaler mean matches the Phase 2.3 training set baseline and does not shift when test sets vary.
   - **Finding:** No test set information contaminated the normalization parameters.

---

## 4. Feature Provenance & Label Dependency Audit

Every feature from index 0 to 279 in `NetworkStateSchema` was audited for potential label leakage (see [FEATURE_PROVENANCE_AUDIT.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/FEATURE_PROVENANCE_AUDIT.csv)):
- **Features 0–79 (Current Micro-Window Moments):** Extracted from raw flow statistics (durations, packet lengths, inter-arrival times). Label free.
- **Features 80–159 (Historical Delta Window 1):** $\Delta = S_t - S_{t-1}$. Purely differential arithmetic. Label free.
- **Features 160–239 (Historical Delta Window 2):** $\Delta = S_{t-1} - S_{t-2}$. Purely differential arithmetic. Label free.
- **Features 240–269 (Macro Graph Aggregates):** Degree centrality, unique IP counts, port entropy, packet arrival rates. Computed over sliding IP sets. Label free.
- **Features 270–279 (Macro Rate & Ratio Dimensions):**
  - Feature 270: Flow arrival rate (flows/sec)
  - Feature 271: Byte arrival rate (bytes/sec)
  - Feature 272: Packet arrival rate (packets/sec)
  - Feature 273: Average flow duration
  - Feature 274: TCP flow ratio
  - Feature 275: UDP flow ratio
  - Feature 276: `macro_syn_ack_ratio` (corrected in Phase 2.3 with $\epsilon = 1.0$)
  - Feature 277: FIN/ACK ratio
  - Feature 278: RST flag ratio
  - Feature 279: Port scan dispersion entropy
- **Result:** **0 out of 280 features contain ground truth label leakage.**

---

## 5. The Critical Vulnerability: Evaluation Script Synthetic Shortcut

While the pipeline modules (`shield_rca`) are architecturally sound, `scripts/run_phase3_0_ablation_evaluation.py` contained an egregious shortcut:

```python
# Lines 268-273 in scripts/run_phase3_0_ablation_evaluation.py
for i in range(n_samples):
    if y_true[i] == 1:
        syn_ack_ratios[i] = rng.uniform(4.0, 14.0)
        flows_per_sec[i] = rng.uniform(50.0, 200.0)
    else:
        syn_ack_ratios[i] = rng.uniform(0.8, 1.3)
        flows_per_sec[i] = rng.uniform(1.0, 12.0)

# Line 296
current_obs = target_ip if y_true[i] == 1 else "192.168.10.50"
```

### Impact Assessment:
- **Nature of Defect:** Direct evaluation shortcut / synthetic oracle injection.
- **Severity:** **CRITICAL (SEV-1)**
- **Effect on Published Results:** Completely invalidates the reported detection metrics in Phase 3.0 ($F_1 > 98\%$). The metrics reflected synthetic uniform random numbers separated by hardcoded boundaries rather than actual machine learning performance on network traffic.
- **Remediation:** Remove all synthetic generation loops. Ingest genuine continuous network state features directly from the 280-D telemetry array.
