# TRINETRA Phase 6.8.2 — Probability Calibration & Operating Threshold Report

**Generated:** 2026-12-18 (Phase 6.8.2)  
**Verified Evidence:** `TRINETRA_PHASE6_8_2_EVAL_RAW.json`, `artifacts/phase6_8_2_charts/03_calibration_reliability_diagrams.png`

---

## 1. Investigation & Resolution of CSE-CIC-IDS2018 Phase 6.6.3 Calibration Failure

Phase 6.6.3 (`TRINETRA_CROSS_DATASET_RELIABILITY_DATA.json`) reported CSE-18 `known_test` ROC-AUC `0.4606`, `unseen_test` ROC-AUC `0.6662`, `0%` uncalibrated recall at `0.60`, and `42.5%` Platt-calibrated recall at `0.50`. Our Phase 6.8.2 controlled diagnosis isolated **three distinct failure causes**:

| Experimental Configuration | CSE-18 Split | ROC-AUC | Thr | Recall | FPR | Brier | 10-Bin ECE |
|---|---|---:|---:|---:|---:|---:|---:|
| **Phase 6.6.3 Legacy (`E2_ep1` + `D3` + `F3_MoE`)** | Known (`n=400`) | `0.4606` | `0.60` | — | — | — | — |
| **Phase 6.6.3 Legacy (`E2_ep1` + `D3` + `F3_MoE`)** | Unseen (`n=400`) | `0.6662` | `0.60` | **`0.0%`** | `0.0%` | `0.2907` | `0.2314` |
| **Phase 6.6.3 Legacy + Val-Fit Platt** | Unseen (`n=400`) | `0.6662` | `0.50` | `42.5%` | `16.5%` | `0.2317` | `0.0507` |
| **`E2_completed` + Mismatched `D3` Scaler (All Unseen)** | Unseen (`n=3,287`) | `0.5781` | `0.60` | `0.0%` | `0.0%` | — | — |
| **`E2_completed` + Fixed `D2` Scaler (Uncalibrated)** | Unseen (`n=3,287`) | **`0.6175`** | `0.60` | `0.0%` | `0.0%` | `0.3885` | `0.3884` |
| **`G1`: `E2_completed` + `D2` + Calib-Platt (`Feb 22`)** | Unseen (`n=3,287`) | `0.6175` | `0.50` / `0.1618` | `0.0%` / `2.66%` | `0.0%` / `1.20%` | `0.3060` | `0.2661` |
| **`G1`: `E2_completed` + `D2` + Calib-Platt (`Feb 22`)** | Known (`n=1,810`) | **`0.5379`** | `0.1618` | `4.00%` | `3.31%` | — | — |
| **`G3_joint_domain_a` + Domain-Specific Platt (`Feb 22`)** | Known (`n=1,810`) | **`0.7006`** | `0.221` (`FPR<=10%`) | **`24.00%`** | `~10%` | **`0.1362`** | **`0.0339`** |
| **`G2_cse18` + Domain-Specific Platt (`Feb 22`)** | Known (`n=1,810`) | `0.5556` | `FPR<=10%` | **`46.00%`** | `~10%` | `0.1440` | `0.0988` |

> [!IMPORTANT]
> Simply aligning `D2_cse_cicids2018/preprocessor_v2.json` immediately recovered `+0.0394` ROC-AUC on full `CSE-18 Unseen` (`0.5781 -> 0.6175`), while 1:1 balanced joint training (`G3_joint_domain_a`) boosted `CSE-18 Known` from `0.4606` to **`0.7006` (`ECE = 0.0339`)**. However, `CSE-18 UnseenTest_Dev` (`Feb 28–Mar 02`) suffers a `2.93x` positive base-rate shift (`0.1327` in `calib` Feb 22 -> `0.3891`), leaving unseen post-Platt ECE at `~0.257–0.266`.

---

## 2. Temperature vs Platt vs Isotonic Comparison (Fitted Exclusively on `calib_anc`)

- **Temperature Scaling** fails when model logits carry both a slope error *and* severe class-prior offset (e.g., positive-weighted `BCE` logits shifted away from `0`).
- **Platt Scaling (Logistic on Logits)** cleanly fixes both scale and prior intercept without overfitting small calibration sets (`Feb 22` `n=1,085`; `Scenario 4` `n=491`), reducing `G3_joint_domain_a` `CSE-18 Known` ECE cleanly to **`0.0339`**, `G2_ctu13` `KnownTest` ECE to **`0.0690`**, and `G2_cic17` `StrictTest` ECE to **`0.0670`**.
- **Isotonic Regression** matches Platt on large `CIC-17` `calib_anc` (`n=10,000`) but exhibits step-wise variance on small `CSE-18` (`n=1,085`) and `CTU-13` (`n=491`) calibration partitions.
- **Threshold Policy:** Fixed `0.60` thresholds fail silently whenever class priors or loss weights compress probabilities below `0.50`; `calib_anc`-selected `FPR<=10%` thresholds recover `24.0%–46.6%` recall strictly without touching test labels.

![Calibration Reliability Diagrams](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_8_2_charts/03_calibration_reliability_diagrams.png)
