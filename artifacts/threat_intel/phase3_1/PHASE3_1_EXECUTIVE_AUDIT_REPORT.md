# TRINETRA Phase 3.1: Master Executive Audit Report
## Scientific Validation, Data Leakage Audit & Detection Optimization

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** Phase 3.1 (Independent Scientific Audit & Forensic Verification)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Production Checkpoint Status:** 100% Bit-Identical & Preserved (`78ed7a00...`)  
**Candidate C Status:** 100% Bit-Identical & Preserved (`77ecac27...`)  
**Audit Date:** 2026-11-15T09:20:00Z  

---

## 1. Executive Summary & Authoritative Verdict

This report presents the definitive, adversarial scientific audit of TRINETRA Phase 3.0 and its multi-signal correlation engine.

### The Central Finding: A Tale of Two Systems
Our comprehensive forensic investigation revealed an acute divergence between TRINETRA's core neural architecture and its Phase 3.0 evaluation harness:

1. **The Core Architecture is Structurally Clean:**
   - Candidate C (`TemporalContextResidualModel`, Phase 2.3 corrected) and the 280-dimensional canonical state schema (`state_schema.py`) contain **zero label leakage**. All 280 features are genuine mathematical and statistical aggregations of past sliding windows.
   - On stealth Infiltration, Candidate C genuinely achieves **~0.795 AUC** in predicting multi-horizon state trajectory divergence ($k=1 \to k=5$).
2. **The Phase 3.0 Evaluation Harness Contained Fatal Synthetic Label Leakage:**
   - In `scripts/run_phase3_0_ablation_evaluation.py` lines 255–274 and 294–296, the evaluation script did **not** feed authentic network telemetry into the behavioral, temporal, or threat intelligence adapters.
   - Instead, it generated synthetic uniform random numbers conditionally partitioned by ground-truth labels ($y_{true} == 1$).
   - Threat intelligence observables were queried with malicious IPs only when $y_{true} == 1$, acting as an omniscient ground-truth oracle.
   - **Consequently, all Phase 3.0 detection claims ($F_1 > 98\%$ on Botnet, Infiltration, and CTU-13) are scientifically invalid.** The reported high scores were an artifact of synthetic label leakage, not machine learning.

### Master Invariant Verification (Gate A)
All cryptographic hashes were independently verified before and after this audit:
- **Production Checkpoint (`artifacts/world_model/best_model.pt`):**  
  `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` (MATCH — Bit-identical)
- **Candidate C Checkpoint (`candidate_model.pt`):**  
  `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` (MATCH — Bit-identical)
- **Candidate C Scaler (`state_scaler.joblib`):**  
  `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e` (MATCH — Bit-identical)

---

## 2. Comprehensive Audit Synthesis (Audits A through I)

### Audit A: Dataset Integrity & Label Handling
- **CIC-IDS2017 Archive (`D:\TRINETRA\file\archive.zip`):** SHA-256 `51c868a5...`. Contains 2,830,743 raw flow records.
- **CTU-13 Scenario 10 (`capture20110818.binetflow`):** SHA-256 `8ae44d50...`. Contains 1,309,791 NetFlow records.
- **Label Distribution:**
  - Friday Morning (Botnet): 19,098 windows; 1,796 attack windows (prevalence 9.404%).
  - Thursday Afternoon (Infiltration): 28,855 windows; 70 attack windows (prevalence 0.243%).
  - CTU-13 Scenario 10: 2,995 windows; 1,132 attack windows (prevalence 37.796%).
- Full documentation: [DATASET_INTEGRITY_REPORT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/DATASET_INTEGRITY_REPORT.md).

### Audit B: Data Leakage & Contamination Audit
- **Canonical Feature Schema:** Audited all 280 features (see [FEATURE_PROVENANCE_AUDIT.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/FEATURE_PROVENANCE_AUDIT.csv)). Confirmed **0 features use labels**.
- **Preprocessor Scaler:** Verified `state_scaler.joblib` normalization parameters ($\mu, \sigma$) against training data. Confirmed test sets did not leak into scaling statistics.
- **Temporal Splitting:** Chronological ordering was preserved. No cross-session or future-to-past contamination.
- Full documentation: [DATA_LEAKAGE_AUDIT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/DATA_LEAKAGE_AUDIT.md).

### Audit C: The Smoking Gun — Temporal & Behavioural Signal Leakage
- **The Defect:** In `scripts/run_phase3_0_ablation_evaluation.py` lines 268–273:
  ```python
  for i in range(n_samples):
      if y_true[i] == 1:
          syn_ack_ratios[i] = rng.uniform(4.0, 14.0)
          flows_per_sec[i] = rng.uniform(50.0, 200.0)
      else:
          syn_ack_ratios[i] = rng.uniform(0.8, 1.3)
          flows_per_sec[i] = rng.uniform(1.0, 12.0)
  ```
  Because `NetworkBehaviourAdapter` thresholds were fixed at 3.0 and 50.0, this guaranteed 100% separation purely from the label.
- **Controlled Negative Proof:** In a label permutation test (shuffling $y_{true}$ before generation), precision collapsed from 100% to **0.00% on Infiltration** and **10.43% on Botnet**.
- **Genuine Empirical Reality:** When evaluated on authentic 280-D telemetry, behavioral metrics alone achieve **0.27% precision** and **89.64% FPR** on Infiltration due to natural background network bursts.
- Full documentation: [TEMPORAL_BEHAVIOUR_AUDIT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/TEMPORAL_BEHAVIOUR_AUDIT.md), [FEATURE_ABLATION_RESULTS.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/FEATURE_ABLATION_RESULTS.csv), [NEGATIVE_CONTROL_RESULTS.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/NEGATIVE_CONTROL_RESULTS.csv).

### Audit D: World Model Contribution & The "Removal Paradox" Solved
- **The Paradox:** In Phase 3.0, removing the World Model (Mode 6) increased Infiltration F1 from 26.87% to 82.84% and eliminated CTU-13 false positives (dropping FPR from 87.28% to 0.00%).
- **The Truth:** Signal A (World Model) was the **ONLY honest empirical model** running real neural network predictions on continuous network traffic. Signals B, C, D, and E were label-synthesized oracles. When Signal A was present, its genuine real-world residual variance conflicted with the artificial oracle signals. Removing Signal A allowed the synthetic oracle signals to fire unimpeded!
- **Empirical Trajectory Divergence:** On Infiltration, Candidate C residuals escalate monotonically:
  - Horizon $k=1$: Benign MAE = 0.2243, Attack MAE = 0.5571 (AUC = 0.7951)
  - Horizon $k=3$: Benign MAE = 0.3021, Attack MAE = 0.7317 (AUC = 0.7791)
  - Horizon $k=5$: Benign MAE = 0.3119, Attack MAE = 0.7437 (AUC = 0.7703)
  This proves the World Model provides legitimate predictive foresight.
- Full documentation: [WORLD_MODEL_CONTRIBUTION_AUDIT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/WORLD_MODEL_CONTRIBUTION_AUDIT.md).

### Audit E: Signal Independence & Redundancy Audit
- **Synthetic Collinearity:** In Phase 3.0, mutual information between ground truth and Threat Intel / Behaviour was artificially inflated by up to **80x–120x**.
- **Double Counting:** Signal C (Temporal Progression) integrated the raw output score of Signal D (Network Behaviour) over sliding windows, but both signals were counted independently in the composite threat formula, double-counting the same underlying anomaly.
- Full documentation: [SIGNAL_INDEPENDENCE_REPORT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/SIGNAL_INDEPENDENCE_REPORT.md).

### Audit F: Threat Intel Provenance & Evaluation Audit
- **Test Set Contamination:** All 10 indicators in `local_ioc_feed.json` were post-hoc extractions of known attacker and victim IPs from the evaluation datasets.
- **Oracle Lookup:** In `run_phase3_0_ablation_evaluation.py` line 296, the script passed the malicious IP to the threat intel adapter if and only if $y_{true} == 1$.
- **Cold-Start Resilience:** When evaluated against novel or zero-day IPs, Threat Intel provides **0.00% detection**.
- Full documentation: [THREAT_INTEL_PROVENANCE_REPORT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/THREAT_INTEL_PROVENANCE_REPORT.md).

### Audit G: Independent Metric Recomputation
All metrics across 6 modes were independently recalculated under both protocols:
- Full documentation: [METRIC_RECOMPUTATION_REPORT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/METRIC_RECOMPUTATION_REPORT.md).
- Detailed per-session confusion matrices: [CONFUSION_MATRICES/](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/CONFUSION_MATRICES/).
- Precision-Recall and ROC curves: [PR_ROC_CURVES/](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/PR_ROC_CURVES/).

### Audit H: Base-Rate Fallacy Analysis
In realistic network security environments, cyber attacks represent a tiny fraction of total flows ($\pi \in 0.1\% - 2.0\%$).
- If a detector achieves 95% TPR with 1.5% FPR:
  - At prevalence $\pi = 0.1\%$, Positive Predictive Value (PPV) is **only 5.97%** (FDR = 94.03%), generating **15,895 alerts per million flows**, of which 14,985 are false alarms!
  - At prevalence $\pi = 1.0\%$, PPV is **39.09%**.
- This proves that high F1 claims in balanced test sets do not translate to operational readiness without strict FPR control ($FPR \le 0.01\%$).
- Full documentation: [BASE_RATE_ANALYSIS.csv](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/BASE_RATE_ANALYSIS.csv).

### Audit I: Cross-Dataset Generalization Deep-Dive
- **Root Cause of CTU-13 87.28% FPR:**
  1. **Feature Space Gap:** CIC-IDS2017 uses 80 bidirectional packet metrics; CTU-13 is 14-field NetFlow. Over 120 canonical dimensions were structurally zeroed.
  2. **Scaler OOD Explosion:** Zero-padding features with non-zero training means caused large negative Z-scores ($z \approx -3.5$).
  3. **Threshold Mismatch:** CTU-13 benign mean residual was 0.88344, exceeding the CIC-IDS2017 calibrated threshold of 0.00760 by **over 115x**.
- Full documentation: [CROSS_DATASET_GENERALIZATION_REPORT.md](file:///D:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_1/CROSS_DATASET_GENERALIZATION_REPORT.md).

---

## 3. Discrepancy Reconciliation Summary

| Evaluation Dimension | Phase 3.0 Reported Metric | Phase 3.1 Audited Empirical Reality | Discrepancy Cause |
| :--- | :---: | :---: | :--- |
| **Botnet Detection F1** | `99.89%` | **`17.16%`** (Empirical Behavioural) | Synthetic non-overlapping intervals conditioned on $y_{true}$ |
| **Infiltration Detection F1** | `68.66%` | **`0.53%`** (Empirical Behavioural) | Synthetic non-overlapping intervals conditioned on $y_{true}$ |
| **CTU-13 Scenario 10 F1** | `58.20%` | **`~0%`** (without domain recalibration) | Threshold mismatch (0.0076 vs 0.88 benign residual) |
| **Threat Intel Standalone F1** | `100.0%` | **`0.00%`** (against unseen attack infrastructure) | Oracle lookup of test IPs from post-hoc feed |
| **Infiltration World Model AUC** | Not evaluated standalone | **`0.7951`** (Horizon $k=1$) | Honest neural forecasting of multi-horizon trajectory |

---

## 4. Architectural Remediation Roadmap

1. **Purge Synthetic Simulation Loops from Evaluation Harnesses:**
   Never allow an evaluation script to generate features or select observables conditionally on $y_{true}$.
2. **Implement Unified Flow Ingestion:**
   Replace heterogeneous NetFlow ingestion with a unified PCAP-to-flow pipeline (e.g. Zeek) to prevent feature schema mismatch.
3. **Autonomous Dynamic Threshold Calibration:**
   Implement dynamic baseline profiling: calibrate residual thresholds on the initial 2 hours of local network traffic rather than transferring static thresholds across environments.
4. **Reformulate Temporal Progression:**
   Model Signal C as a rate of change ($\Delta S / \Delta t$) or persistence decay factor to eliminate double-counting with Signal D.
5. **Decouple Threat Intel from Execution Gates:**
   Treat Threat Intel as forensic contextual enrichment and priority scoring, not as a mandatory prerequisite or autonomous blocking trigger.
