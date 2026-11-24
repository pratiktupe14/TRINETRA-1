# TRINETRA Phase 3.2.1: CIC-IDS2017 Dataset & Partitioning Audit

**Project:** TRINETRA — Predictive Autonomous Cyber Defence System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Audit Phase:** 3.2.1 (CIC-IDS2017 Dataset Audit)  
**Safety Status:** `SAFE_MODE=True` (Strictly Enforced; Read-Only)  
**Date:** 2026-11-24  

---

## 1. Executive Summary

This audit conducted an independent empirical examination of the official CIC-IDS2017 dataset located in the verified archive:
`D:\TRINETRA\file\archive.zip` (SHA-256: `51c868a526d3ad493ca0cdd6630d9cb608b6818c19a5bb883c017bf3ad48b666`).

### Key Audit Findings:
1. **Thursday Infiltration Test Partition Contains ZERO Attacks:** In the original `Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv` file, all 36 Infiltration flows occur between rows 66,383 and 224,706 (23.0% to 77.9% of the file). The final 22.1% of the file (rows 224,707 to 288,602) consists of **100% benign traffic**. Consequently, a standard 60/20/20 chronological split places 28 attacks in Train, 8 attacks in Validation, and **0 attacks in Test**.
2. **Evaluation Metrics on Thursday Infiltration Are Mathematically Degenerate:** Because the test partition has zero positive instances ($P = 0$), True Positives ($TP$) are identically 0, Recall is undefined ($0/0$), and ROC-AUC / PR-AUC cannot be calculated. Phase 3.2's reported evaluation of Infiltration was solely an evaluation of benign false positives, not attack detection.
3. **Friday Botnet Chronological Partition Is Viable:** In `Friday-WorkingHours-Morning.pcap_ISCX.csv`, the 1,966 Botnet flows span from row 24,072 to 191,022 (12.6% to 100.0% of the session). The 60/20/20 chronological split successfully provides 1,299 training attacks, 296 validation attacks, and 371 test attacks.

---

## 2. Comprehensive File-Level Inventory

| Session File | Total Rows | Columns | Benign Count | Attack Count | Attack Class | Attack % | Missing Values | Infinite Values | Duplicates (%) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Friday Morning (Botnet)** | 191,033 | 79 | 189,067 | 1,966 | Bot | 1.029% | 28 | 216 | 6,888 (3.61%) |
| **Thursday Afternoon (Infil)** | 288,602 | 79 | 288,566 | 36 | Infiltration | 0.012% | 18 | 396 | 35,630 (12.35%) |

### Data Hygiene Notes:
- **Missing / Infinite Values:** Missing values occur primarily in `Flow Bytes/s` due to zero-duration division. Infinite values occur in `Flow Packets/s` and `Flow Bytes/s`. The clean evaluation pipeline's `SchemaValidator` correctly rejects or imputes these prior to inference.
- **Duplicate Flows:** Thursday Afternoon contains 35,630 duplicate flow records (12.35%), typical of retransmitted TCP SYN/ACK handshakes and port scans.

---

## 3. Chronological Attack Distribution & Partitioning Analysis

### A. Friday-Morning (Botnet) Chronological Split
- **Attack Flow Index Span:** Min Row: 24,072 | Max Row: 191,022 (Spans 12.6% to 100.0% of file).
- **Chronological Split (60% Train, 20% Val, 20% Test):**
  - **Train Partition (Rows 0 to 114,619):** 114,620 flows | 1,299 Botnet attacks (1.13% prevalence).
  - **Validation Partition (Rows 114,620 to 152,826):** 38,207 flows | 296 Botnet attacks (0.77% prevalence).
  - **Test Partition (Rows 152,827 to 191,032):** 38,206 flows | 371 Botnet attacks (0.97% prevalence).
- **Audit Determination:** **VALID CHRONOLOGICAL SPLIT**. Both benign and attack traffic are distributed across all three chronological partitions.

### B. Thursday-WorkingHours-Afternoon (Infiltration) Chronological Split
- **Attack Flow Index Span:** Min Row: 66,383 | Max Row: 224,706 (Spans 23.0% to 77.9% of file).
- **Chronological Split (60% Train, 20% Val, 20% Test):**
  - **Train Partition (Rows 0 to 173,161):** 173,162 flows | 28 Infiltration attacks.
  - **Validation Partition (Rows 173,162 to 230,881):** 57,720 flows | 8 Infiltration attacks.
  - **Test Partition (Rows 230,882 to 288,601):** 57,720 flows | **0 Infiltration attacks (0.00% prevalence)**.
- **Root Cause:**
  In the official CIC-IDS2017 schedule, the infiltration scenario was executed between 14:19 and 15:45. Following the compromise, the data collection network continued recording ambient benign traffic until 17:00. The post-attack quiescent period constitutes the final 57,720 flows of the dataset.

> [!WARNING]
> **Methodological Consequence:** Any strict chronological holdout of the final 15% to 20% of `Thursday-WorkingHours-Afternoon-Infilteration.pcap_ISCX.csv` contains zero attack flows. In Phase 3.2, evaluating the test partition yielded $TP=0$, $FN=0$, and $FP=5,772$ (under Config 8), with undefined Recall and AUC. 

---

## 4. Recommendations for Infiltration Evaluation

To evaluate Infiltration without randomly shuffling flows (which breaks time-series dependencies):
1. **Cross-Session Benign Warmup:** Use Tuesday or Wednesday full benign sessions for baseline calibration and model warmup, and evaluate across the entire active Thursday infiltration period (rows 60,000 to 230,000).
2. **Event-Centered Partitioning:** Formally partition Thursday Afternoon into:
   - *Pre-Attack Baseline:* Rows 0 to 65,000 (Warmup / Calibration).
   - *Attack Event Window:* Rows 65,001 to 225,000 (Detection Evaluation).
   - *Post-Attack Recovery:* Rows 225,001 to 288,602 (Recovery / False Alarm Evaluation).
3. **Transparent Reporting:** Never report Infiltration detection metrics on a partition with zero positive samples without explicitly flagging $P=0$ and undefined Recall.
