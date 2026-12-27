# TRINETRA Phase 6.6.3 — Live Preprocessing Verification Report

**Target Pipeline:** `RealtimeFlowAggregator` (`1 us` experimental stabilization) -> `NetworkStateEncoder` (`experimental_state_vector`) -> `CandidateInferencePreprocessor` -> `ShadowIntelligenceService`  
**Verified Session Dataset:** `1,736` captured `280-D` live states (`MON-3D07CAA2AC`, `D:\TRINETRA\tmp\phase6_6_3_live\captured_states_all.npz`)

---

## 1. Contract & Schema Verification

- **Loaded Contract:** `E1_cic17_fusion` (`schema_version = 2.0.0-research`, `scaler_kind = research_v2_json`, `use_symlog = True`, `clip_z = 12.0`, `constant_feature_count = 32`).
- **Missing Artifact Guard:** Models without compatible artifacts (e.g., `Stat_HistGBDT_Baselines`, 560-D) remain enforced to abstain (`ABSTAIN_NO_PREPROCESSOR`) with zero raw-state fallback.
- **Double Transformation Lock:** Re-submitting an already preprocessed array with `input_stage="preprocessed:research_v2_json"` cleanly raised `DoubleTransformationError` (`double_transform_blocked = True`).
- **Production Isolation Check:** Evaluating `PredictiveService` (`best_model.pt`) across `100` freshly captured `MON-3D07CAA2AC` live states produced `production_invariance_max_abs_diff = 0.0` (`risk_mean = 0.0789`, `std = 0.0139`).

---

## 2. Live Before vs After Feature Distribution Audit (`n = 1,736` States)

| Statistic | Raw Captured 280-D State (`before`) | Preprocessed Input (`after CandidateInferencePreprocessor`) |
|---|---:|---:|
| Minimum | `-5,508.0` | `-12.0` |
| Median | `53.713` | `0.1411` |
| 95th Percentile | `7,431,601.0` | `3.0667` |
| Maximum | `1,360,000,057,344.0` (`1.36e12`) | `12.0` |
| Mean L2 State Norm | `114,660,517,671.87` | `30.9571` |
| Fraction `|x| > 1e6` | `0.118596` (`11.86%`) | `0.0` (`all_finite_after = True`) |
| Fraction `|z| > 3.0` (active dims) | N/A | `0.0615` (`6.15%`) |
| Fraction Clipped `|z| >= 12.0` | N/A | `0.008494` (`0.85%`) |
| Constant-Column Violation Fraction | `0.7697` (live noise on CIC-17 constant dims) | Zeroed (`constant_features_masked = 32`) |

**Micro-Duration Flow Stabilization Check:** Across `2,921` completed live flows (`204` zero-duration flows `< 1 us`), legacy flow rates reached `1,360,000,000,000.0 B/s` whereas the `1 us` experimental floor (`byte_count / max(duration_s, 1e-6)`) bounded the maximum flow rate to `1.36e9 B/s`, preventing unclipped denominator blow-up before symlog standardization.
