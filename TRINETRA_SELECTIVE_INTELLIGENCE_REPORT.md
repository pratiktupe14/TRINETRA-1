# TRINETRA Phase 6.8.2 — OOD Detection & Selective Intelligence Report

**Generated:** 2026-12-18 (Phase 6.8.2)  
**Verified Evidence:** `TRINETRA_PHASE6_8_2_EVAL_RAW.json`, `artifacts/phase6_8_2_charts/04_selective_risk_coverage_curves.png`

---

## 1. Selective Prediction Risk-Coverage Behavior

Predictions are ranked from lowest combined uncertainty (`0.25 * mahalanobis_diag_z + mc_epistemic_std + 0.15 * aleatoric_sigma`) to highest, abstaining on the highest-uncertainty fraction:

| Model & Evaluation Split | 100% Coverage Error (AUC) | 90% Coverage Error (AUC) | 70% Coverage Error (AUC) | 50% Coverage Error (AUC) | Scientific Verdict |
|---|---:|---:|---:|---:|---|
| **G3_ctu13** (`CTU-13 KnownTest`) | `39.81%` (`0.6296`) | `39.12%` (`0.6410`) | `34.41%` (`0.6288`) | **`30.16%`** (`0.6283`) | **Monotonic `-9.65%` error reduction** via uncertainty abstention |
| **G3_joint_domain_a** (`CSE-18 KnownTest`) | `16.46%` (`0.7006`) | **`15.22%` (`0.7072`)** | `18.86%` (`0.6623`) | `16.69%` (`0.6218`) | Optimal selective filtering around **90% coverage** (`-1.24%` err, `+0.0066` AUC); aggressive `<70%` abstention removes high-anomaly true positives alongside tail errors |
| **G3_cse18_transfer** (`CSE-18 KnownTest`) | `16.52%` (`0.6809`) | **`15.41%` (`0.6983`)** | `19.10%` (`0.6503`) | `17.02%` (`0.6077`) | `90%` coverage improves ranking (`+0.0174` AUC) cleanly |

---

## 2. Consumer Wi-Fi & Unsupported Domain Abstention Verification

Testing `DomainCompatibilityAssessor` on a synthetic `live_280d` consumer Wi-Fi state (`65.0%` IPv6 fraction, `31.4%` dims `|z|>3`, `20.0%` trained-constant mask mismatch, `uncertainty=1.8`):
- **Compatibility Status:** **`OOD_DOMAIN_SHIFT`** (`domain_compatibility = 0.35`, `ood_detected = True`, `ood_score = 0.54`).
- **Gate Action:** **`force_abstain = True`** (`abstain_reason = "FEATURE_DISTRIBUTION_DRIFT (31.4% dims |z|>3); CONSTANT_MASK_MISMATCH (20.0% trained-constant dims non-zero)"`).
- **Pre-Onset Policy:** `live_280d` and `CIC-IDS2017` keep multi-horizon attack forecasting disabled as **`N/A`** (`UNSUPPORTED_LIVE_DOMAIN_NO_WALLCLOCK_TRAINING`). Consumer Wi-Fi probabilities remain uncalibrated without suitable labeled local traffic.

![Selective Risk-Coverage Curves](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_8_2_charts/04_selective_risk_coverage_curves.png)
