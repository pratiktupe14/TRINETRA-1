# Domain-Separated Network Trajectory Forecasting, Out-of-Distribution Abstention, and Non-Bypassable Multi-Agent Cyber Remediation

**Authors:** TRINETRA Engineering & Security Research Team (SIH26153)  
**System Version:** TRINETRA v1.0 (`SAFE_MODE=True`, Offline Research Release)

---

## Abstract

Network intrusion systems traditionally focus on post-hoc packet classification while leaving two critical operational gaps unresolved: (1) continuous short-horizon anticipation of aggregate network state dynamics prior to full attack saturation, and (2) fail-closed safety governance around automated defensive response. We present **TRINETRA v1.0**, a decoupled predictive cybersecurity intelligence and self-healing research architecture combining a canonical 280-dimensional behavioral state representation (`Domain A`), a strictly segregated 65-dimensional / 31-dimensional unidirectional NetFlow boundary (`Domain B`), uncertainty- and OOD-aware multi-domain temporal convolutional models (`Candidates C–G`), and a non-bypassable deterministic **19-check Guardian Safety Engine** governing an **11-node LangGraph CyberHeal orchestrator**. Evaluated across **39,040,445 raw network flows** spanning CIC-IDS2017 (`2,830,743`), CSE-CIC-IDS2018 (`16,233,002`), and CTU-13 (`19,976,700`), we demonstrate three key empirical findings: (a) context-aware residual forecasting reduces 1-step CIC-IDS2017 Z-MAE by `17.48%` over persistence (`0.235423` vs `0.285287`) while explicitly revealing why raw reconstruction error fails precision gates (`15.17%`); (b) domain-separated uncertainty modeling (`G3_joint_domain_a`, `388,966` params) achieves `0.8094` CIC-17 Strict ROC-AUC, `0.7006` CSE-18 Known ROC-AUC (`ECE 0.0339`), and `0.7584` 30-second pre-onset hazard discrimination on uniform-bin evaluation while honestly bounding failure under `2.93x` unseen cross-day prevalence shift (`0.5648`) and botnet transfer (`0.5048`); and (c) fail-closed OOD abstention plus cryptographic SHA-256 human-approval fencing enables measurable policy verification (`HTTP 403 -> HTTP 200` rollback in isolated `127.0.0.1` labs) with **zero host OS mutations**.

---

## I. Introduction & Problem Formulation

Solving **SIH26153** requires separating legitimate empirical forecasting gains from dangerous overclaiming. Prior internal audits revealed that naïve flattening of heterogenous NetFlow and bidirectional CICFlowMeter schemas introduces silent padding bias, while low continuous forecasting error (MAE) does not automatically translate into separable security decisions under extreme class imbalance and temporal cadence shifts.

TRINETRA addresses these challenges through four design principles:
1. **Zero-Identifier 280-D Domain A vs. Unidirectional Domain B Segregation:** Removing IPs/MACs/hostnames prevents trivial host memorization and keeps 65-D/31-D CTU-13 Argus records out of 280-D World Model tensors.
2. **Causal Multi-Horizon Conditioning & Hazard Calibration:** Modeling continuous inter-window lag $\log(1+\Delta\tau)$ and monotonic cumulative hazard at `30s, 60s, 120s, 300s` where authentic wall-clock timestamps exist.
3. **Training-to-Inference Contract Alignment & Mahalanobis OOD Abstention:** Guaranteeing identical `symlog` + train-fitted `StandardScaler` transforms and surfacing `INSUFFICIENT_EVIDENCE` when live traffic drifts outside training support.
4. **Non-Bypassable Safety Governance (`Policy v4.2.0`):** Decoupling predictive anomaly inference from real-world action via Guardian safety checks, SHA-256 approval locking, execution fencing, and `SAFE_MODE=True`.

---

## II. Dataset Curation & Leakage-Free Experimental Protocol

| Corpus | Raw Flows | Representation | Cadence | Eval Regime & Integrity |
|---|---:|---|---|---|
| CIC-IDS2017 | `2,830,743` | `280-D` Domain A (`283,052` rows) | `10`-flow sliding windows | `0` anchor overlap (`train/val/calib/StrictTest_Dev`) |
| CSE-CIC-IDS2018 | `16,233,002` | `280-D` Domain A (`10,569` rows) | `30s` time bins (`10` days) | Day-isolated Known (`16.57%` pos) vs Unseen (`38.91%` pos) |
| CTU-13 | `19,976,700` | `65-D` Domain B (`15,802` rows) | `30s` bins (`13` scenarios) | Scenario-isolated (`Known`, `Unseen`, `Murlo Scen 8`) |

All preprocessing transforms (`symlog`, missingness masks, and `StandardScaler`) are fit **strictly on training partitions** and serialized with explicit model manifests checked prior to inference.

---

## III. Experimental Results & Negative Findings

### A. Continuous Dynamics vs. Threat Discrimination
On CIC-IDS2017 Protocol A, `Candidate C` (`195,912` params) achieved `0.235423` Z-MAE (`+17.48%` over Persistence `0.285287`, `+19.85%` over frozen Production `StateResidualDynamicsModel` `0.293729`). However, its binary detection precision (`15.17% < 25%`) and Botnet discrimination (`0.5604 < 0.70`) triggered an automatic **UNPROMOTED** governance veto.

### B. Multi-Domain Candidate G (`G1`–`G3`) Evaluation
- **`G1_CalibratedBaseline_E2_D2_Platt`** corrected preprocessing skew (`CSE-18 Unseen` ROC-AUC `0.5781 -> 0.6175`, ECE `0.3884 -> 0.2661`).
- **`G2_joint_domain_a` (`377,041` params)** reached `0.7860` CIC-17 Strict ROC-AUC and `0.5973` on `CSE-18 Unseen`.
- **`G3_joint_domain_a` (`388,966` params)** achieved top overall discrimination on in-domain strict evaluations: **`0.8094` CIC-17 Strict ROC-AUC**, **`0.7006` CSE-18 Known ROC-AUC (`ECE 0.0339`, `Brier 0.1362`)**, **`0.7584` 30s** and **`0.6664` 300s** pre-onset hazard ROC-AUC (`median lead = 285.0s`, `event_recall = 28.57%`), at `11.59 ms` CPU P50 (`24.06 ms` GPU P50, `60.1 MB` peak VRAM).
- **`G3_ctu13` (`249,226` params)** reached `0.6296` CTU-13 Known ROC-AUC while selective uncertainty filtering reduced error rate from `39.81% -> 30.16%` (`-9.65%`) at 50% coverage.

### C. Negative Empirical Results (Crucial Scientific Disclosure)
Under unseen distribution shift (`CSE-18 Unseen` `2.93x` base-rate shift; `CTU-13 Murlo Scenario 8` unseen botnet), `G3_joint_domain_a` degrades to `0.5648` ROC-AUC (`0/5` events warned at 30s pre-onset), and `G3_ctu13` scores `0.5048` on Murlo. Zero models surpass Persistence in raw CSE-18 `k=1` state reconstruction (`-7.39%` to `-31.13%`). Consequently, **0/25** research models are promoted to autonomous remediation authority.

---

## IV. CyberHeal Controlled Self-Healing Verification

Across **20 controlled defensive security scenarios** (`Phase 6.9.1`) and **6 end-to-end v1.0 demonstrations** (`Phase 6.9.3`), TRINETRA verified:
- **100% Guardian Enforcement:** Unknown hosts, conflicting/stale evidence, `CRITICAL` infrastructure assets, broad CIDRs (`/0`–`/23`), shell command injection, and unpromoted experimental triggers are deterministically refused.
- **Measurable Loopback Policy Enforcement:** Inside disposable `127.0.0.1` user-space proxies, approved attacker restriction transitions traffic from HTTP `200 -> HTTP 403` while legitimate traffic stays `HTTP 200`, and verification rollback restores `HTTP 200` with `0` host OS firewall changes.
- **Persistence & Audit Integrity:** `257` operational incidents preserved bit-identical alongside hash-chained `audit_events` and isolated `pytest` execution (`568+` regression tests).

---

## V. Conclusion

TRINETRA v1.0 establishes a scientifically honest, engineering-hardened research platform for predictive cybersecurity research: strong in-domain multi-horizon hazard estimation (`0.7584` 30s ROC-AUC) and causal state forecasting (`+17.48%` Z-MAE) paired with strict OOD abstention, cryptographic human governance, and verifiable `SAFE_MODE=True` remediation.
