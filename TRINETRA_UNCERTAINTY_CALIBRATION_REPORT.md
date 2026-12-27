# TRINETRA — Phase 6.3 Uncertainty & Probability Calibration Report

**Date:** 2026-12-17  
**Workspace:** `D:\TRINETRA\TRINETRA-main`  
**Implementation:** [conformal_calibration.py](file:///d:/TRINETRA/TRINETRA-main/src/shield_rca/world_model/conformal_calibration.py)  
**Target Coverage:** `90.0%` (`alpha = 0.10`), calibrated strictly on independent held-out calibration partitions (`CIC17 calib = 21,029`, `CSE18 Thu-22-02 = 1,085`, `CTU13 Scen-4 = 491`).

---

## 1. Empirical Prediction Interval Coverage & Width Summary

| Model | Evaluation Split | Raw Gaussian Cov (Mean Width) | Split Conformal Cov (Mean Width) | Causal ACI Cov (Mean Width) | Benign / Attack Conf Cov |
|---|---|---:|---:|---:|---|
| **`E1_cic17_fusion`** | `CIC17_ProtoA_Test_Dev` | `92.00%` (`1.9590`) | **`89.47%`** (`1.7267`) | **`90.00%`** (`1.5150`) | `89.08%` / `90.52%` |
| **`E1_cic17_fusion`** | `CIC17_ProtoC_Unseen_Dev` | `92.06%` (`2.1867`) | **`89.35%`** (`1.9178`) | **`90.00%`** (`1.5790`) | `89.38%` / `88.55%` |
| **`E1_cic17_fusion`** | `CIC17_MondayBenign` (NegCtrl) | `93.09%` (`1.8265`) | **`90.86%`** (`1.6130`) | **`90.02%`** (`1.4020`) | `90.86%` / N/A |
| **`E1_cic17_fusion`** | `ZeroShot_CSE18_KnownTest` (Shift!) | `87.97%` (`2.4968`) | **`83.71%`** (`2.1849`) | **`89.94%`** (`2.6037`) | `83.36%` / `85.47%` |
| **`D2_Baseline`** | `CSE18_KnownTest_Dev` | **`78.34%`** (`1.7432`) | **`89.51%`** (`2.8317`) | **`89.91%`** (`2.8501`) | `89.78%` / `88.13%` |
| **`D2_Baseline`** | `CSE18_UnseenTest_Dev` | **`74.40%`** (`1.5861`) | **`88.45%`** (`2.5716`) | **`90.03%`** (`2.5689`) | `88.55%` / `88.29%` |
| **`E2_domain_aware_ep1`** | `CSE18_KnownTest_Dev` | `91.35%` (`2.0190`) | **`89.86%`** (`1.8683`) | **`89.85%`** (`1.8592`) | `89.68%` / `90.76%` |
| **`E2_domain_aware_ep1`** | `CSE18_UnseenTest_Dev` | `88.85%` (`1.6911`) | **`86.72%`** (`1.5784`) | **`89.94%`** (`1.6655`) | `86.65%` / `86.83%` |
| **`E3_wbce_cse18`** | `CSE18_KnownTest_Dev` | `92.47%` (`2.0152`) | **`90.36%`** (`1.7746`) | **`89.86%`** (`2.0162`) | `90.34%` / `90.42%` |
| **`E3_wbce_cse18`** | `CSE18_UnseenTest_Dev` | `91.41%` (`1.8505`) | **`88.72%`** (`1.6337`) | **`89.94%`** (`1.6962`) | `88.67%` / `88.80%` |
| **`E3_focal_cse18`** | `CSE18_KnownTest_Dev` | `92.77%` (`3.1933`) | **`90.81%`** (`2.6984`) | **`90.17%`** (`2.3680`) | `90.64%` / `91.64%` |
| **`E3_wbce_ctu13`** | `CTU13_KnownTest_Dev` | `96.47%` (`2.9948`) | **`89.32%`** (`1.6080`) | **`89.93%`** (`1.5005`) | `89.68%` / `88.78%` |
| **`E3_wbce_ctu13`** | `CTU13_Fresh_Murlo_Untouched` | `95.76%` (`2.9717`) | **`86.13%`** (`1.5959`) | **`89.97%`** (`1.8585`) | `86.11%` / `86.15%` |
| **`E3_focal_ctu13`** | `CTU13_Fresh_Murlo_Untouched` | `95.92%` (`2.9835`) | **`86.19%`** (`1.5812`) | **`89.97%`** (`1.8458`) | `86.09%` / `86.28%` |

---

## 2. Feature-Group, Horizon & Domain-Shift Behavior

1. **Fixing Both Under-Coverage and Conservative Over-Width:**
   - On `Candidate D2`, raw Gaussian `log_sigma` severely under-covered (`78.34%` Known, `74.40%` Unseen); Split Conformal restored **`89.51%` / `88.45%`**.
   - On Candidate E models (with `nll_loss_weight=0.03` vs `0.01`), raw Gaussian tended slightly over-conservative (`91.4%–96.5%`); per-horizon/per-group Split Conformal sharpened interval widths by **12%–46%** (`CTU-13` width `2.99 -> 1.61`, `CIC-17` `1.96 -> 1.73`) while hitting `89.3%–90.8%` in-domain.
2. **Per-Feature-Group Balance (`280-D` at `k=1`):**
   - In-domain `E1_cic17_fusion` Split Conformal achieved near-exact nominal coverage across every semantic group: `continuous=89.62%`, `flags=89.98%`, `shape=89.76%`, `endpoints=89.94%`, `macro=89.51%`.
   - On `E3_wbce_cse18`, `UnseenTest` exhibited mild drop on `endpoints` (`80.56%`) and `macro` (`86.35%`) due to unseen Infiltration/Botnet day variance.
3. **Domain-Shift Degradation & Causal ACI Recovery:**
   - Under severe cross-dataset shift (**`E1 ZeroShot CIC17 -> CSE18`**), static Split Conformal dropped to **`83.71%`** overall and collapsed to **`6.57%`** on `endpoints` (because `CIC-17` endpoints were largely masked at calibration time while `CSE-18` endpoints are active). Similarly, on **unseen botnet `Murlo`** (`CTU-13`), static Split Conformal dropped from `89.32%` (`Known`) to `86.13%` (`Murlo`).
   - **Causal Rolling ACI (`gamma=0.03`)** successfully adapted step-by-step using strictly realized `t-1` errors, restoring coverage to **`89.94%`** (`ZeroShot CSE18`) and **`89.97%`** (`Fresh Murlo`) — achieving **`89.65%–90.17%`** across every single split tested.

---

## 3. Hazard Probability Calibration (Platt / Temperature Scaling)

- Post-hoc Platt/Temperature scaling fitted on independent `calib` `H=300s` logits drastically reduced Expected Calibration Error (ECE) on in-domain/unseen shifts where raw weighted/focal probabilities were uncalibrated:
  - `E3_focal_cse18` KnownTest `H=300s`: Raw ECE `0.3775` -> Platt ECE **`0.0137`** (`Brier = 0.0472`).
  - `E3_wbce_ctu13` Fresh Murlo `H=300s`: Raw ECE `0.2027` -> Platt ECE **`0.1196`** (`H=30s: 0.0961 -> 0.0171`).
  - `E3_focal_ctu13` Fresh Murlo `H=300s`: Raw ECE `0.2783` -> Platt ECE **`0.1308`** (`H=30s: 0.2527 -> 0.0048`).
- **Assumptions & Limitations:** Split Conformal coverage guarantees assume exchangeability between calibration and evaluation windows; ACI removes exchangeability requirements for marginal long-run `k=1` coverage at the cost of transient miscoverage during abrupt step changes (`gamma=0.03`) and cannot be applied instantly to `H=300s` targets without waiting 300s for label realization. Probability calibration assumes stationary base event rates; on splits with extreme prevalence shifts (`CTU-13 Unseen n=25`, `80%` positive), calibration transfers poorly (`Platt ECE = 0.4038–0.5397`).
