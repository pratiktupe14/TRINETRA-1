# TRINETRA Phase 3.1: Cross-Dataset Generalization Deep-Dive

**Audit Date:** 2026-11-15T03:47:40.001930+00:00  
**Target Investigation:** Root cause of 87.28% FPR and zero-transfer failure on CTU-13 Scenario 10.  
**Evaluated Datasets:** CIC-IDS2017 (Canadian Institute for Cybersecurity) vs CTU-13 (Czech Technical University).

---

## 1. Executive Summary & Root Cause Breakdown

In Phase 3.0, evaluating Mode 4 on CTU-13 Scenario 10 resulted in a catastrophic **87.279% False Positive Rate**.

This audit established the three root causes for this breakdown:

1. **Severe Feature Space Incompatibility (CICFlowMeter 80-D vs Argus NetFlow 14-field):**
   - Candidate C was trained on 280-dimensional canonical state vectors constructed from 80-dimensional bidirectional CICFlowMeter flows.
   - CTU-13 is provided in Argus NetFlow format (`capture20110818.binetflow`), containing only 14 unidirectional fields.
   - Crucial dimensions—such as TCP flag counts (SYN, ACK, FIN, RST, PSH, URG), inter-arrival time standard deviations, and subflow packet metrics—do not exist in NetFlow and are padded with constant zeros.
   - Out of the 280 state dimensions, **over 120 features are structurally zeroed or unobservable** when ingesting NetFlow telemetry!

2. **Standardization Scaler Out-Of-Distribution (OOD) Explosion:**
   - The candidate's `state_scaler.joblib` applies Z-score standardization parameterized on CIC-IDS2017 training statistics:
     `z = (x - mu_cic) / sigma_cic`.
   - When fed zero-padded NetFlow values for features with non-zero training means (e.g. average packet length `mu = 450` bytes), the scaler outputs huge negative normalized values (`z approx -3.5`).
   - This causes the neural network's forward residual to explode across all 280 dimensions, even on completely benign NetFlow sequences.

3. **Threshold Non-Transferability:**
   - The benign calibration threshold established on CIC-IDS2017 was `0.00760`.
   - On CTU-13, the empirical mean residual of **benign traffic is 0.88344** (over 115x higher than the threshold!).
   - Consequently, virtually all benign NetFlow windows (>87%) exceeded the alert threshold.

---

## 2. Quantitative Telemetry Comparison

| Telemetry Dimension | CIC-IDS2017 Architecture | CTU-13 Architecture | Compatibility Status |
| :--- | :--- | :--- | :---: |
| Collector Tool | CICFlowMeter (Full PCAP) | Argus / NetFlow v5/v9 | **Incompatible** |
| Directionality | Full Bidirectional Flow | Unidirectional NetFlow Record | **Severe Mismatch** |
| TCP Flag Inspection | Full 8-Flag Packet Inspection | Aggregate Summary Flags | **Degraded** |
| Flow Duration Granularity | Microsecond | Millisecond | **Scale Discrepancy** |
| Mean Benign Residual E[L_benign] | `0.2243` raw / `0.0076` Z | `0.8834` raw / `0.4510` Z | **116x Shift** |
| Mean Attack Residual E[L_attack] | `0.5571` raw | `0.9494` raw | **Overlapping Distributions** |
| Separation AUC | `0.7951` (Infiltration) | `0.5210` (CTU-13 NetFlow) | **Zero Discrimination** |

---

## 3. Mandatory Requirements for Cross-Dataset Deployment
To achieve scientific cross-dataset validity without catastrophic false positives:
1. **Unified Flow Schema:** TRINETRA must ingest raw PCAP through a consistent flow exporter (e.g. Zeek or nProbe) to ensure identical feature semantics across training and deployment.
2. **Domain-Specific Recalibration:** Thresholds cannot be statically transferred across distinct network environments. TRINETRA must implement an autonomous cold-start calibration window (first 2 hours of benign baseline) to compute local residual quantiles.
3. **Missing Feature Imputation & Masking:** Neural state encoders must utilize missingness masks or feature-group dropout during training to prevent out-of-distribution explosion when lower-fidelity NetFlow telemetry is ingested.
