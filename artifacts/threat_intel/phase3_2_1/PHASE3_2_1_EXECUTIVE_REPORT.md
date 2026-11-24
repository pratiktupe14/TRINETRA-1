# TRINETRA Phase 3.2.1: Master Executive Forensic Audit Report
## Benchmark Integrity, Class Coverage & Detection Behaviour Audit

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (Forensic Audit & Benchmark Integrity)  
**Evaluation Mode:** Independent Forensic Audit & Scientific Validation (Read-Only)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Production Checkpoint Status:** 100% Bit-Identical & Preserved (`78ed7a00...`)  
**Candidate C Status:** 100% Bit-Identical & Preserved (`77ecac27...`)  
**Candidate C Scaler Status:** 100% Bit-Identical & Preserved (`91c97144...`)  
**Audit Date:** 2026-11-24  

---

## 1. Executive Summary & Authoritative Invariant Verification

This report delivers the authoritative forensic audit of TRINETRA Phase 3.2 ("Clean Evaluation Harness, Temporal Signal Redesign & Adaptive Baseline Calibration"). 

Acting under strict independent scientific review, this audit investigated whether Phase 3.2's reported PASS verdict and detection metrics represent genuine machine-learned threat forecasting capability, or whether they resulted from operational, statistical, or evaluation defects.

### Authoritative Invariant Audit (Gate A):
Prior to, during, and after all audit procedures, all production and candidate checkpoints were cryptographically verified bit-identical:
- **Production World Model** (`artifacts/world_model/best_model.pt`): `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4` (**MATCH**)
- **Candidate C Model** (`candidate_model.pt`): `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592` (**MATCH**)
- **Candidate C Scaler** (`state_scaler.joblib`): `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e` (**MATCH**)

Documented in: [CHECKPOINT_INTEGRITY_REPORT.txt](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/CHECKPOINT_INTEGRITY_REPORT.txt).

---

## 2. Forensic Findings Summary: The Five Structural Failures of Phase 3.2

While Phase 3.2 successfully decoupled telemetry from labels in its data loading architecture and implemented an adaptive baseline calibrator with verified scale floors, the evaluation benchmark itself suffered from five catastrophic failures:

```mermaid
flowchart TD
    subgraph Execution & Runner Defects
        A["Failure 1: Raw Feature Mean Passed as Residual<br/>np.mean(features[i]) > 100 vs thresh 0.50"] --> D["Signal A permanently HIGH (100% samples)"]
        B["Failure 2: Dummy IP Entity Collision<br/>target_ip = '192.168.10.50' for all samples"] --> E["Signal C perpetual persistence (100% samples)"]
        D --> F["Corroboration: num_corroborating >= 2"]
        E --> F
        F --> G["Category: SUSPICIOUS -> alerts = 1 on 100% of samples<br/>(ALWAYS-POSITIVE PREDICTOR: FPR = 100%)"]
    end

    subgraph Data & Slicing Defects
        H["Failure 3: CTU-13 Scenario 10 Slicing<br/>30k rows sliced during peak storm (597 attacks, 3 benign)"] --> I["F1 = 99.75% was an illusion of 99.5% attack prevalence!"]
        J["Failure 4: Thursday Infiltration Chronological Split<br/>All 36 attacks occurred before row 225k"] --> K["Final 20% test partition had ZERO attacks (P=0, Recall undefined)!"]
        L["Failure 5: Permutation Test Flaw<br/>Permuted precision = Prevalence for all-ones classifier"] --> M["Negative control passed deceptively!"]
    end
```

### Detailed Breakdown:
1. **Config 8 is a Degenerate Always-Positive Predictor ($FPR = 100\%$):**
   - In `inference_runner.py`, `aggregate_residual` was populated with `float(np.mean(features[i]))`. In unnormalized 280-D space, the mean of packet counts, flow durations, and byte rates is $> 50.0$.
   - `WorldModelSignalAdapter` has a high-severity threshold of $0.50$. Thus, Signal A evaluated to anomalous with score $1.0$ on **100% of samples**.
   - Concurrently, all samples were hardcoded to IP `"192.168.10.50"`, causing `TemporalProgressionAdapter` to accumulate perpetual persistence, locking Signal C into anomalous status on 100% of samples.
   - The correlation engine requires $\ge 2$ corroborating signals for `SUSPICIOUS`. With Signals A and C both locked to anomalous, the engine predicted `alert = 1` for **every single sample across all sessions**.
   - Result: Friday Botnet ($FPR = 100\%$, Precision = $10.54\% = \text{Prevalence}$); Thursday Infiltration ($FPR = 100\%$, 5,772 false alarms); CTU-13 Scenario 10 ($FPR = 100\%$).
2. **The CTU-13 F1 = 99.75% Illusion:**
   - In `run_phase3_2_evaluation.py`, Scenario 10 was sliced to 30,000 flows during a peak attack storm. The holdout test partition contained 597 attacks and only 3 benign samples ($99.50\%$ prevalence).
   - An always-positive classifier on this slice gets 597 TP, 3 FP, 0 FN, and 0 TN, yielding Precision = 99.50%, Recall = 100.0%, and F1 = 99.75%!
   - This was an illusion of extreme class imbalance: the classifier was simply predicting "positive" for everything, and 99.5% of the data happened to be attacks.
   - Evaluating FPR on $N=3$ samples is statistically uninformative ($95\%\text{ CI} = [43.85\%, 100.00\%]$).
3. **Thursday Infiltration Test Partition Contained ZERO Attacks:**
   - All 36 Infiltration flows in `Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv` occur between rows 66,383 and 224,706 ($23\%$ to $78\%$ of file). The final 22.1% of the file is purely benign.
   - Under the 60/20/20 chronological split, the test partition had **0 attacks**. True Positives were identically 0, and Recall was mathematically undefined ($0/0$). Phase 3.2 evaluated only benign traffic on Thursday Infiltration.
4. **Flawed Negative Control Design:**
   - For any classifier that outputs all ones, the empirical precision under any permutation of labels is algebraically identical to the dataset prevalence:
     $$\text{Precision}(\tilde{y}, \mathbf{1}) = \frac{\sum_{i=1}^N \tilde{y}_i}{N} = \frac{P}{N} \equiv \text{Prevalence}$$
   - Phase 3.2 observed that permuted precision equaled prevalence (10.54%) and concluded that no leakage existed. In reality, the control simply confirmed that Config 8 was predicting 100% ones!
5. **Raw Predictions Were Not Archived:**
   - Only summary JSON files with aggregate counters (`tp, fp, tn, fn`) and degenerate single-point PR/ROC curves were saved. Raw sample-level prediction arrays were discarded.

---

## 3. Authoritative Recomputed Benchmark Performance

Summary of audited metrics (from [CONFUSION_MATRIX_RECOMPUTATION.csv](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/CONFUSION_MATRIX_RECOMPUTATION.csv)):

| Session | Configuration | Samples | Pos / Neg | Pred (+) | TPR (Recall) | FPR | Precision | Balanced Acc | Audit Classification |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Friday Botnet** | **Config 1:** World Model Only | 3,822 | 403 / 3,419 | 0 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| | **Config 4:** Adaptive Baseline | 3,822 | 403 / 3,419 | 121 | 1.24% | 3.39% | 4.13% | 48.92% | Controlled FPR, Near-Zero Recall |
| | **Config 5:** Behaviour + Temporal | 3,822 | 403 / 3,419 | 678 | 11.17% | 18.51% | 6.64% | 46.33% | Severe False Positives ($FPR = 18.5\%$) |
| | **Config 8:** Full Correlation | 3,822 | 403 / 3,419 | 3,822 | 100.00% | 100.00% | 10.54% | 50.00% | **ALWAYS-POSITIVE DEFECT** |
| | **Config 9:** Correlation w/o WM | 3,822 | 403 / 3,419 | 0 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| **Thursday Infil** | **Config 1:** World Model Only | 5,772 | 0 / 5,772 | 0 | N/A | 0.00% | 0.00% | 100.00% | **ALWAYS-NEGATIVE DEFECT** |
| | **Config 4:** Adaptive Baseline | 5,772 | 0 / 5,772 | 131 | N/A | 2.27% | 0.00% | 97.73% | Moderate False Positives |
| | **Config 5:** Behaviour + Temporal | 5,772 | 0 / 5,772 | 1,232 | N/A | 21.34% | 0.00% | 78.66% | Severe False Positives ($FPR = 21.3\%$) |
| | **Config 8:** Full Correlation | 5,772 | 0 / 5,772 | 5,772 | N/A | 100.00% | 0.00% | 0.00% | **ALWAYS-POSITIVE DEFECT** |
| **CTU-13 Scen 10** | **Config 1:** World Model (Refused) | 600 | 597 / 3 | 0 | 0.00% | 0.00% | 0.00% | 50.00% | **ALWAYS-NEGATIVE DEFECT** |
| | **Config 4:** Adaptive Baseline | 600 | 597 / 3 | 450 | 74.87% | 100.00% | 99.33% | 37.44% | Severe FP ($3/3$ benign alarmed) |
| | **Config 8:** Full Correlation | 600 | 597 / 3 | 600 | 100.00% | 100.00% | 99.50% | 50.00% | **ALWAYS-POSITIVE DEFECT** |

---

## 4. Operational Viability Under Bayesian Base Rates

At realistic enterprise attack base rates ($0.1\%$ to $5.0\%$, from [BASE_RATE_REANALYSIS.csv](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/BASE_RATE_REANALYSIS.csv)):
- **Config 8:** Generates **95,000 to 99,900 false alerts per 100,000 flows** (FDR: $95.0\%$ to $99.9\%$). Standalone automated blocking or alerting is completely unviable.
- **Config 5:** Generates **17,500 to 18,500 false alerts per 100,000 flows** (FDR: $96.9\%$ to $99.9\%$), yielding prohibitive SOC alert fatigue.
- **Config 4:** Generates **3,200 to 3,400 false alerts per 100,000 flows**, but detects only $1.24\%$ of attacks.

---

## 5. Formal Verdict

# **OFFICIAL AUDIT VERDICT: FAIL**
### Sub-Category Determinations:
1. **Software Implementation Status:** **PASS** (Harness structure, validators, and scale floors are sound; regression tests pass).
2. **Benchmark Integrity:** **FAIL** (Predictions collapsed to always-positive; curves are degenerate; raw outputs were not archived).
3. **Detection Effectiveness:** **FAIL / UNVALIDATED** (Zero genuine multi-signal discrimination demonstrated).
4. **Domain Generalization:** **FAIL / UNSUPPORTED** (NetFlow domain shift correctly refused; cross-dataset capability unproven).
5. **Production Readiness:** **STRICTLY PROHIBITED** (Promotion to production or live shadow telemetry prohibited).
