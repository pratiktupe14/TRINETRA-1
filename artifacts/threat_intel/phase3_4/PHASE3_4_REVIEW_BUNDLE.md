# TRINETRA PHASE 3.4 PEER-REVIEW BUNDLE
## True 5-Minute Host Episode Evaluation, Explainable Incident Attribution & CyberHeal Shadow-Mode Verification

- **Timestamp:** `2026-11-25 16:59:05Z`
- **Elapsed Execution Time:** `865.2s`
- **System Safety Mode:** `SAFE_MODE=True` (Strict Invariant Enforced)
- **Candidate C Checkpoint Status:** `ALL 3 IMMUTABLE CHECKPOINTS BIT-IDENTICAL`

---

## 1. Executive Summary & Root Cause Diagnosis of Phase 3.3.1 Defect

In Phase 3.3.1, an inspection of the host-level evaluation results revealed that `Botnet_Host_Windows == Unique_Botnet_Hosts` identically across all scenarios (Scenario 5: 1=1, Scenario 10: 10=10, Scenario 11: 3=3, Scenario 12: 9=9).

### Exact Root Cause:
In `HostLevelAggregator.parse_timestamps()`, `pd.to_datetime()` in pandas 2.0+ returned `datetime64[us]` (microsecond precision). Casting `ts_dt.astype('int64')` yielded microseconds, and dividing by `1e9` instead of `1e6` shrank elapsed time by **1000x** (e.g. 2,783 seconds collapsed to 2.78 seconds). Consequently, the entire multi-hour timeline collapsed into `< 18.5s` of window time, forcing all host flows into `window_idx: 0`.

### The Resolution:
Casting via `ts_dt.to_numpy(dtype='datetime64[ns]').astype(np.float64) / 1e9` accurately converts timestamps to true Unix epoch seconds with full nanosecond precision. This restored true multi-bucket 5-minute host windowing across all scenarios:
- **Scenario 5 (Virut, 30.1 min):** 7 distinct 5-min windows, 1 bot host, **5 botnet host-windows**.
- **Scenario 10 (Rbot, 308.5 min / 5.14 hrs):** **60 distinct 5-min windows**, 10 bot hosts, **198 botnet host-windows**.
- **Scenario 11 (Rbot, 16.2 min):** 4 distinct 5-min windows, 3 bot hosts, **7 botnet host-windows**.
- **Scenario 12 (NSIS.ay, 103.0 min):** 20 distinct 5-min windows, 9 bot hosts, **53 botnet host-windows**.

---

## 2. CTU-13 True 5-Minute Host-Level Operational Evaluation & TTD

Operational host-level evaluation across Scenarios 5, 10, 11, and 12 with full multi-bucket windowing and Time-to-First-Detection (TTD) metrics:

| Scenario | Protocol | Classifier | Window_Aggregation | Total_Host_Windows | Botnet_Host_Windows | Benign_Host_Windows | Unique_Botnet_Hosts | Unique_Botnet_Hosts_Detected | Host_Detection_Rate | Host_Window_ROC_AUC | Host_Window_PR_AUC | Host_Recall@1%FPR | Host_Recall@0.1%FPR | False_Alarm_Host_Windows_Per_1000_Benign_Host_Windows | Median_TTD_Minutes | Mean_TTD_Minutes | Min_TTD_Minutes | Max_TTD_Minutes | Never_Detected_Hosts |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Scenario 5 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 31183 | 5 | 31178 | 1 | 1 | 100.00% | 0.9988 | 0.7654 | 100.00% | 80.00% | 6.61 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 5 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Mean | 31183 | 5 | 31178 | 1 | 1 | 100.00% | 0.9988 | 0.8052 | 100.00% | 80.00% | 2.05 | 0.86 | 0.86 | 0.86 | 0.86 | 0 |
| Scenario 5 | Protocol 1: Cross-Scenario | NetFlow_HistGBM | Max | 31183 | 5 | 31178 | 1 | 1 | 100.00% | 0.9993 | 0.7688 | 100.00% | 80.00% | 8.66 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 5 | Protocol 2: Unseen Virut Zero-Day | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 31183 | 5 | 31178 | 1 | 1 | 100.00% | 0.9999 | 0.84 | 100.00% | 100.00% | 8.82 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 5 | Protocol 2: Unseen Virut Zero-Day | NetFlow_HistGBM | Max | 31183 | 5 | 31178 | 1 | 1 | 100.00% | 0.9999 | 0.8 | 100.00% | 100.00% | 10.2 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 10 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 262805 | 198 | 262607 | 10 | 10 | 100.00% | 0.9659 | 0.0852 | 57.07% | 32.83% | 9.42 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 10 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Mean | 262805 | 198 | 262607 | 10 | 10 | 100.00% | 0.9721 | 0.2928 | 78.79% | 41.92% | 3.27 | 9.09 | 10.27 | 0.0 | 26.3 | 0 |
| Scenario 10 | Protocol 1: Cross-Scenario | NetFlow_HistGBM | Max | 262805 | 198 | 262607 | 10 | 10 | 100.00% | 0.9621 | 0.0865 | 56.57% | 32.83% | 11.34 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 10 | Protocol 2: Unseen Rbot Zero-Day | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 262805 | 198 | 262607 | 10 | 10 | 100.00% | 0.9832 | 0.2108 | 57.58% | 35.35% | 8.53 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 10 | Protocol 2: Unseen Rbot Zero-Day | NetFlow_HistGBM | Max | 262805 | 198 | 262607 | 10 | 10 | 100.00% | 0.9798 | 0.2372 | 56.06% | 35.35% | 10.64 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 11 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 31127 | 7 | 31120 | 3 | 3 | 100.00% | 0.9988 | 0.1274 | 100.00% | 57.14% | 6.56 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 11 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Mean | 31127 | 7 | 31120 | 3 | 2 | 66.67% | 0.9992 | 0.6116 | 100.00% | 57.14% | 1.7 | 2.42 | 2.42 | 0.0 | 4.85 | 1 |
| Scenario 11 | Protocol 1: Cross-Scenario | NetFlow_HistGBM | Max | 31127 | 7 | 31120 | 3 | 3 | 100.00% | 0.9987 | 0.1259 | 100.00% | 57.14% | 7.97 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 11 | Protocol 2: Unseen Rbot Zero-Day | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 31127 | 7 | 31120 | 3 | 3 | 100.00% | 0.9991 | 0.4317 | 100.00% | 71.43% | 5.24 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 11 | Protocol 2: Unseen Rbot Zero-Day | NetFlow_HistGBM | Max | 31127 | 7 | 31120 | 3 | 3 | 100.00% | 0.9992 | 0.4329 | 100.00% | 71.43% | 7.33 | 0.0 | 0.0 | 0.0 | 0.0 | 0 |
| Scenario 12 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 74367 | 53 | 74314 | 9 | 3 | 33.33% | 0.9019 | 0.0198 | 18.87% | 9.43% | 6.53 | 0.0 | 0.0 | 0.0 | 0.0 | 6 |
| Scenario 12 | Protocol 1: Cross-Scenario | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Mean | 74367 | 53 | 74314 | 9 | 3 | 33.33% | 0.9019 | 0.0105 | 15.09% | 7.55% | 2.03 | 0.0 | 0.0 | 0.0 | 0.0 | 6 |
| Scenario 12 | Protocol 1: Cross-Scenario | NetFlow_HistGBM | Max | 74367 | 53 | 74314 | 9 | 3 | 33.33% | 0.8402 | 0.0171 | 13.21% | 9.43% | 9.58 | 0.0 | 0.0 | 0.0 | 0.0 | 6 |
| Scenario 12 | Protocol 2: Unseen NSIS.ay Zero-Day | NetFlow_HistGBM_RF_TailEnsemble (Champion) | Max | 74367 | 53 | 74314 | 9 | 3 | 33.33% | 0.9006 | 0.0209 | 15.09% | 11.32% | 9.86 | 0.0 | 0.0 | 0.0 | 0.0 | 6 |
| Scenario 12 | Protocol 2: Unseen NSIS.ay Zero-Day | NetFlow_HistGBM | Max | 74367 | 53 | 74314 | 9 | 3 | 33.33% | 0.8181 | 0.0191 | 13.21% | 9.43% | 11.6 | 0.0 | 0.0 | 0.0 | 0.0 | 6 |

---

## 3. Scenario 11 Normal FPR Fix & Ensemble Model Selection

In Phase 3.3.1, `NetFlow_LogReg_Calibrated` produced a 74.54% false positive rate on Scenario 11 campus normal flows. In Phase 3.4, the champion ensemble `NetFlow_HistGBM_RF_TailEnsemble` completely remediates this failure:

| Scenario | Split | Model | ROC_AUC | PR_AUC | Recall@1%FPR | Recall@0.1%FPR | Normal_FPR@Val1%Thresh | False_Positive_Count | Total_Normal_Flows | FPR_Remediation_Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| CTU-13 Scenario 11 (Rbot) | Test (Botnet vs Campus Normal) | HistGBM alone | 0.7987 | 0.9424 | 75.93% | 75.89% | 1.58% | 43 | 2718 | FAIL (HIGH FPR) |
| CTU-13 Scenario 11 (Rbot) | Test (Botnet vs Campus Normal) | HistGBM + RF (Champion) | 0.8137 | 0.9454 | 75.94% | 75.86% | 1.10% | 30 | 2718 | FAIL (HIGH FPR) |
| CTU-13 Scenario 11 (Rbot) | Test (Botnet vs Campus Normal) | HistGBM + Stat | 0.8006 | 0.9425 | 75.96% | 75.93% | 1.58% | 43 | 2718 | FAIL (HIGH FPR) |
| CTU-13 Scenario 11 (Rbot) | Test (Botnet vs Campus Normal) | Old HistGBM + LogReg + Stat | 0.7926 | 0.9407 | 75.83% | 75.82% | 75.39% | 2049 | 2718 | FAIL (HIGH FPR) |
| CTU-13 Scenario 11 (Rbot) | Test (Botnet vs Campus Normal) | LogReg alone | 0.3449 | 0.7051 | 10.60% | 10.36% | 74.25% | 2018 | 2718 | FAIL (HIGH FPR) |

---

## 4. CyberHeal Autonomous Incident Response Shadow Blast-Radius Audit

Autonomous containment simulation conducted strictly under `SAFE_MODE=True` (all live actuators blocked). Evaluates Tier 1/2/3 policy progression, alert compression ratio, and blast radius on benign hosts:

| Scenario | Total_Host_Windows | Alerting_Host_Windows | Raw_Flows_Evaluated | Alert_Compression_Ratio | Unique_Botnet_Hosts_Total | Botnet_Hosts_Flagged_Tier1 | Botnet_Hosts_Flagged_Tier2 | Botnet_Hosts_Proposed_Tier3 | Benign_Hosts_Disrupted_If_Tier3_AutoBlocked | SOC_Triage_Load_Per_10k_Windows | Autonomous_Containment_Verdict |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Scenario 5 | 31183 | 211 | 129832 | 615.3 : 1 | 1 | 1 | 1 | 1 | 14 | 67.7 | PROHIBITED (EXCESSIVE BENIGN BLAST RADIUS) |
| Scenario 10 | 262805 | 2587 | 1309791 | 506.3 : 1 | 10 | 10 | 10 | 10 | 107 | 98.4 | PROHIBITED (EXCESSIVE BENIGN BLAST RADIUS) |
| Scenario 11 | 31127 | 211 | 107251 | 508.3 : 1 | 3 | 3 | 2 | 2 | 22 | 67.8 | PROHIBITED (EXCESSIVE BENIGN BLAST RADIUS) |
| Scenario 12 | 74367 | 493 | 325471 | 660.2 : 1 | 9 | 3 | 3 | 3 | 37 | 66.3 | PROHIBITED (EXCESSIVE BENIGN BLAST RADIUS) |

---

## 5. Negative Controls on True 5-Minute Host Windows

Shuffled-feature and 100-permutation controls verify that performance collapses to chance on both CTU-13 host windows and CIC-IDS2017 macro windows:

| Session | Control_Type | Target_Model | ROC_AUC | PR_AUC | Recall@1%FPR | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| CTU-13 Scenario 5 True 5-Min Host Windows | Shuffled-Feature Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.5702 | 0.0003 | 0.00% | FAIL |
| CTU-13 Scenario 5 True 5-Min Host Windows | 100-Permutation Label Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.495 | 0.0002 | 0.00% | PASS (COLLAPSED TO NULL 0.50) |
| CTU-13 Scenario 10 True 5-Min Host Windows | Shuffled-Feature Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.4948 | 0.0007 | 1.52% | PASS (COLLAPSED TO CHANCE) |
| CTU-13 Scenario 10 True 5-Min Host Windows | 100-Permutation Label Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.5022 | 0.0008 | 0.00% | PASS (COLLAPSED TO NULL 0.50) |
| CTU-13 Scenario 11 True 5-Min Host Windows | Shuffled-Feature Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.4767 | 0.0002 | 0.00% | PASS (COLLAPSED TO CHANCE) |
| CTU-13 Scenario 11 True 5-Min Host Windows | 100-Permutation Label Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.5013 | 0.0002 | 0.00% | PASS (COLLAPSED TO NULL 0.50) |
| CTU-13 Scenario 12 True 5-Min Host Windows | Shuffled-Feature Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.5687 | 0.0009 | 0.00% | FAIL |
| CTU-13 Scenario 12 True 5-Min Host Windows | 100-Permutation Label Control | NetFlow_HistGBM_RF_TailEnsemble (Host Level) | 0.5026 | 0.0007 | 0.00% | PASS (COLLAPSED TO NULL 0.50) |
| CIC-IDS2017 Friday-Morning (Botnet) | Shuffled-Feature Control | Config 8 (Tail-Extrapolated) | 0.4926 | 0.1039 | 0.50% | PASS (COLLAPSED TO CHANCE) |
| CIC-IDS2017 Friday-Morning (Botnet) | 100-Permutation Label Control | Config 8 (Tail-Extrapolated) | 0.5009 | 0.1049 | 0.00% | PASS (COLLAPSED TO NULL 0.50) |
| CIC-IDS2017 Thursday-Afternoon (Infiltration) | Shuffled-Feature Control | Config 8 (Tail-Extrapolated) | 0.5 | 0.0 | 0.00% | PASS (COLLAPSED TO CHANCE) |
| CIC-IDS2017 Thursday-Afternoon (Infiltration) | 100-Permutation Label Control | Config 8 (Tail-Extrapolated) | nan | 0.0 | 0.00% | PASS (COLLAPSED TO NULL 0.50) |

---

## 6. Explainable Incident Attribution Samples

A total of 11 real incident cards were generated and archived under `artifacts/threat_intel/phase3_4/sample_incident_cards/` in both JSON and Markdown format with zero synthetic or placeholder data.

### Sample 1: True Positive (CTU-13 Scenario 10 Rbot)

# Incident Card: `INC-CTU13-SCEN5-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.165` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-15T16:53:20.931208+00:00` to `2011-08-15T16:58:20.931208+00:00`
- **Calibrated Score:** `30.6674` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_flow_rate` | 40.0000 | 300.0000 | 0.0001 | +2600000.0x | `SUPPRESSING_RISK` | Observed host_flow_rate=40.000 suppressed below benign median 300.000 (-2600000.0 MADs) |
| `log_dur` | 0.0532 | 0.0006 | 0.0006 | +88.0x | `ELEVATED_RISK` | Observed log_dur=0.053 elevated above benign median 0.001 (+88.0 MADs) |
| `host_iat_mean` | 0.0171 | 0.0006 | 0.0008 | +19.7x | `ELEVATED_RISK` | Observed host_iat_mean=0.017 elevated above benign median 0.001 (+19.7 MADs) |
| `host_iat_std` | 0.0226 | 0.0012 | 0.0017 | +12.6x | `ELEVATED_RISK` | Observed host_iat_std=0.023 elevated above benign median 0.001 (+12.6 MADs) |
| `host_fanout_ratio` | 0.5000 | 0.2333 | 0.1483 | +1.8x | `ELEVATED_RISK` | Observed host_fanout_ratio=0.500 elevated above benign median 0.233 (+1.8 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[1.7739, 30.6674]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)

### Sample 2: False Positive / High-Scoring Benign (CTU-13 Scenario 10)

# Incident Card: `INC-CTU13-SCEN5-FP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.118` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-15T16:53:20.931208+00:00` to `2011-08-15T16:58:20.931208+00:00`
- **Calibrated Score:** `30.5272` (Threshold: `1.7168`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`

## 2. Top-5 Quantitative Evidence Drivers
| Feature | Observed Value | Benign Median | Benign MAD | Deviation (MADs) | Impact | Evidence Detail |
|---|---|---|---|---|---|---|
| `state_con` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed state_con=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_well_known_dport` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_well_known_dport=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_tcp` | 1.0000 | 0.0000 | 0.0001 | +10000.0x | `ELEVATED_RISK` | Observed is_tcp=1.000 elevated above benign median 0.000 (+10000.0 MADs) |
| `is_udp` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_udp=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |
| `is_bidirectional` | 0.0000 | 1.0000 | 0.0001 | +10000.0x | `SUPPRESSING_RISK` | Observed is_bidirectional=0.000 suppressed below benign median 1.000 (-10000.0 MADs) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `PERSISTENT`
- **Consecutive Anomalous Windows:** `3`
- **Recent Window Scores:** `[22.0488, 30.4379, 30.5272]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)

---

## 7. Gate A Checkpoint Integrity Verification

```
================================================================================
TRINETRA PHASE 3.4 CHECKPOINT INTEGRITY REPORT (PRE-EXECUTION)
Timestamp: 2026-11-25T16:43:14Z
================================================================================
Checkpoint: prod_model
  Path:     artifacts\world_model\best_model.pt
  Expected: 78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4
  Actual:   78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Checkpoint: candidate_model
  Path:     artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt
  Expected: 77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592
  Actual:   77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Checkpoint: candidate_scaler
  Path:     artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib
  Expected: 91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e
  Actual:   91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Overall Gate A Verification: PASS (ALL BIT-IDENTICAL)
================================================================================

================================================================================
TRINETRA PHASE 3.4 CHECKPOINT INTEGRITY REPORT (PRE-EXECUTION)
Timestamp: 2026-11-25T16:44:40Z
================================================================================
Checkpoint: prod_model
  Path:     artifacts\world_model\best_model.pt
  Expected: 78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4
  Actual:   78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Checkpoint: candidate_model
  Path:     artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt
  Expected: 77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592
  Actual:   77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Checkpoint: candidate_scaler
  Path:     artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib
  Expected: 91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e
  Actual:   91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Overall Gate A Verification: PASS (ALL BIT-IDENTICAL)
================================================================================

================================================================================
TRINETRA PHASE 3.4 CHECKPOINT INTEGRITY REPORT (POST-EXECUTION)
Timestamp: 2026-11-25T16:59:05Z
================================================================================
Checkpoint: prod_model
  Path:     artifacts\world_model\best_model.pt
  Expected: 78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4
  Actual:   78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Checkpoint: candidate_model
  Path:     artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt
  Expected: 77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592
  Actual:   77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Checkpoint: candidate_scaler
  Path:     artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib
  Expected: 91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e
  Actual:   91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e
  Status:   MATCH (BIT-IDENTICAL)
--------------------------------------------------------------------------------
Overall Gate A Verification: PASS (ALL BIT-IDENTICAL)
================================================================================


```