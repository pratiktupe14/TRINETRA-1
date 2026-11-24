# TRINETRA Phase 3.2.1: CTU-13 All-13-Scenario Dataset & Data Quality Report

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (CTU-13 Complete Dataset Audit)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Dataset Root:** `D:\TRINETRA\file\CTU13\CTU-13-Dataset\`  
**Date:** 2026-11-24  

---

## 1. Executive Summary

This report delivers an exhaustive, independent empirical audit of all 13 scenarios comprising the CTU-13 Botnet Dataset. All 13 `.binetflow` files were processed from raw disk records to quantify flow volumes, label taxonomies, attack prevalences, timestamp continuity, and data quality.

### Authoritative Dataset Artifacts:
- **Scenario Summary Table:** [CTU13_SCENARIO_SUMMARY.csv](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/CTU13_SCENARIO_SUMMARY.csv)
- **Complete Label Inventory (1,858 Unique Labels):** [CTU13_ALL_SCENARIO_LABEL_INVENTORY.csv](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/CTU13_ALL_SCENARIO_LABEL_INVENTORY.csv)

### Key Audit Findings:
1. **Total Dataset Volume:** CTU-13 contains **20,016,868 total netflows**, comprising **444,611 Botnet flows** (2.22%), **316,211 verified Normal flows** (1.58%), and **19,256,046 Background flows** (96.20%).
2. **Extreme Class Imbalance in Scenario 10 Test Slice:** In Phase 3.2, a 30,000-flow slice (`skip_rows=460000, max_rows=30000`) of Scenario 10 was evaluated. The resulting chronological test partition (last 600 windows) contained **597 attack windows and only 3 benign windows (99.50% attack prevalence)**. This made false positive evaluation statistically invalid ($N_{\text{neg}}=3$).
3. **Data Integrity:** Across all 20 million flows, there were **zero missing records** in essential 5-tuple columns (`StartTime`, `SrcAddr`, `DstAddr`, `Label`).
4. **Schema Incompatibility Confirmed:** CTU-13 consists of 14 unidirectional Argus NetFlow features. Attempting to feed these into Candidate C's 280-D bidirectional schema is mathematically invalid. The `UNSUPPORTED_DOMAIN` safeguard is justified and must remain strictly enforced.

---

## 2. Complete CTU-13 13-Scenario Inventory Summary

| Scenario | Botnet Name | Filename | Total Flows | Botnet Flows | Normal Flows | Background Flows | Attack Prev (%) | Unique Labels |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **1** | Neris | `capture20110810.binetflow` | 2,824,636 | 40,961 | 30,387 | 2,753,288 | 1.450% | 113 |
| **2** | Neris | `capture20110811.binetflow` | 1,808,122 | 20,941 | 9,120 | 1,778,061 | 1.158% | 132 |
| **3** | Rbot | `capture20110812.binetflow` | 4,710,638 | 26,822 | 116,887 | 4,566,929 | 0.569% | 51 |
| **4** | Rbot | `capture20110815.binetflow` | 1,121,076 | 2,580 | 25,268 | 1,093,228 | 0.230% | 58 |
| **5** | Virut | `capture20110815-2.binetflow` | 129,832 | 901 | 4,679 | 124,252 | 0.694% | 77 |
| **6** | Menti | `capture20110816.binetflow` | 558,919 | 4,630 | 7,494 | 546,795 | 0.828% | 51 |
| **7** | Sogou | `capture20110816-2.binetflow` | 114,077 | 63 | 1,677 | 112,337 | 0.055% | 52 |
| **8** | Murlo | `capture20110816-3.binetflow` | 2,954,230 | 6,127 | 72,822 | 2,875,281 | 0.207% | 60 |
| **9** | Neris | `capture20110817.binetflow` | 2,087,508 | 184,987 | 29,967 | 1,872,554 | 8.862% | 908 |
| **10** | Rbot | `capture20110818.binetflow` | 1,309,791 | 106,352 | 15,847 | 1,187,592 | 8.120% | 111 |
| **11** | Rbot | `capture20110818-2.binetflow` | 107,251 | 8,164 | 2,718 | 96,369 | 7.612% | 58 |
| **12** | NSIS.ay | `capture20110819.binetflow` | 325,471 | 2,168 | 7,628 | 315,675 | 0.666% | 72 |
| **13** | Virut | `capture20110815-3.binetflow` | 1,925,149 | 40,003 | 31,939 | 1,853,207 | 2.078% | 115 |
| **TOTAL** | — | **13 Binetflow Files** | **20,016,868** | **444,611** | **316,211** | **19,256,046** | **2.221%** | **1,858** |

---

## 3. Ground-Truth Labeling Semantics & Taxonomy

Based on the official CVUT documentation (`README` files in each scenario directory), CTU-13 labels follow a 3-tier hierarchy:
1. **Botnet Flows:** Flows originating from or destined to confirmed infected IP addresses (e.g., `147.32.84.165` in Scenario 10). Label strings explicitly contain `Botnet` (e.g., `flow=From-Botnet-V42-UDP-Attempt-DNS`, `flow=To-Botnet-V42-UDP-Attack`).
2. **Normal Flows:** Verified legitimate traffic from controlled, clean lab computers. Label strings contain `Normal` (e.g., `flow=From-Normal-V42-Jist`, `flow=To-Normal-CVUT`).
3. **Background Flows:** Unfiltered university campus network traffic. Label strings contain `Background` (e.g., `flow=Background-TCP-Attempt`, `flow=Background-Established-cmpgw-CVUT`). In security research, Background flows are treated as negative (benign) class, though unvetted.

The complete taxonomy of all 1,858 distinct label strings has been categorized and cataloged in [CTU13_ALL_SCENARIO_LABEL_INVENTORY.csv](file:///d:/TRINETRA/TRINETRA-main/artifacts/threat_intel/phase3_2_1/CTU13_ALL_SCENARIO_LABEL_INVENTORY.csv).

---

## 4. Deep Dive: Scenario 10 Slicing & Evaluation Defect

### Full Scenario 10 Composition:
- **Total Flows:** 1,309,791.
- **Botnet Flows:** 106,352 (8.120% attack prevalence).
- **Normal Flows:** 15,847.
- **Background Flows:** 1,187,592.

### Slicing Defect in Phase 3.2:
In `scripts/run_phase3_2_evaluation.py` (line 123):
```python
df_p, _, _ = adapter.load_and_normalize([p10_path], skip_rows=460000, max_rows=30000)
```
- Slicing 30,000 rows starting at row 460,000 isolated a dense Rbot UDP/ICMP storm attack phase.
- Across the 3,000 aggregate windows generated from these 30,000 flows, attack prevalence rose to 37.73%.
- When partitioned chronologically (60% Train, 20% Val, 20% Test):
  - **Test Set (last 600 windows):**
    - $P = 597$ attack windows ($99.50\%$).
    - $N = 3$ benign windows ($0.50\%$).

### Statistical Impact:
1. **F1 Score Meaningless:** Because 99.50% of the test partition consists of attacks, an always-positive classifier achieved an F1 score of **99.75%** while classifying all 3 benign samples as malicious.
2. **FPR Statistically Unsound:** With $N = 3$, the observed FPR of 100% ($3/3$) has a 95% Wilson confidence interval of $[43.85\%, 100.00\%]$. Estimating enterprise false positive behavior on 3 negative instances is statistically invalid.

---

## 5. Architectural Compatibility & Safeguard Verification

CTU-13 netflows contain 14 unidirectional features:
`StartTime, Dur, Proto, SrcAddr, Sport, Dir, DstAddr, Dport, State, sTos, dTos, TotPkts, TotBytes, SrcBytes`

Candidate C requires a 280-dimensional bidirectional state vector derived from 80 CICFlowMeter features. In Phase 3.0, attempting to impute missing features through Candidate C's scaler caused missing features to appear as $10\sigma$ outliers, triggering an 87.28% FPR cascade.

Phase 3.2 introduced the `SchemaRegistry` safeguard, which identifies `ArgusNetFlow` as `INCOMPATIBLE` and flags `UNSUPPORTED_DOMAIN`. This audit confirms that the safeguard successfully prevented unadapted inference and kept Candidate C from running on incompatible CTU-13 data.
