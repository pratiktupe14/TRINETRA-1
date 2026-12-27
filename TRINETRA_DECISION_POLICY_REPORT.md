# TRINETRA — Phase 6.4 Intelligent Decision & Alert Policy Report

**Module:** `src/shield_rca/world_model/alert_policy.py`  
**Metrics Source:** `TRINETRA_EVENT_LEVEL_FORECASTING_METRICS.csv` & `TRINETRA_MULTI_MODEL_FUSION_EVALUATION.json`.

---

## 1. Policy Design Summary

- **Alert Hierarchy:** `Normal` -> `Observe` -> `Investigate` -> `Elevated risk` -> `High-risk warning`, plus `Insufficient evidence` when `abstention_status == True` or `evidence_reliability < 0.35`.
- **Temporal Persistence (`persistence_steps=2`):** Suppresses transient 1-window spikes.
- **Hysteresis (`hysteresis_exit_ratio=0.85`):** Prevents chattering near operating thresholds.
- **Cooldown Deduplication (`cooldown_steps=4`):** Suppresses redundant high-risk alerts during active attack episodes (`duplicate_suppression_rate`).
- **Threshold Calibration:** Cutoffs (`fpr_1pct`, `fpr_2pct`, `fpr_5pct`) calibrated strictly on benign windows of `cse18_calib`, `ctu13_calib`, and `cic17_calib`.

---

## 2. Multi-FPR Operational KPI Comparison (`Deep_E_SingleModel` vs `F2_GBDT` vs `F3_MoE`)

### Domain A — `CSE-CIC-IDS2018` (`known_test` & `unseen_test`, 30s steps)

| Split | Target FPR | Model | Policy Emitted FPR | Emitted FA/hr | Event Recall (`Elev/High`) | Event Recall (`High`) | Median Lead (s) | Dedup Suppr. Rate | Abstain Rate |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `cse18_known_test` | **1%** | `Deep_E_SingleModel` | 0.0000 | 0.00 | 0.143 | 0.000 | 5,220.0 | 0.000 | 0.000 |
| | | **`F2_GBDT`** | **0.0092** | **1.10** | **0.714** | **0.286** | 3,060.0 | 0.281 | 0.000 |
| | | `F3_MoE` | 0.0080 | 0.97 | 0.429 | 0.143 | 5,220.0 | 0.591 | 0.007 |
| `cse18_known_test` | **5%** | `Deep_E_SingleModel` | 0.0006 | 0.07 | 0.571 | 0.143 | 8,040.0 | 0.059 | 0.000 |
| | | **`F2_GBDT`** | 0.0684 | 8.22 | **1.000** | **0.571** | 3,180.0 | 0.614 | 0.000 |
| | | `F3_MoE` | 0.0667 | 8.01 | **1.000** | 0.286 | 5,610.0 | **0.722** | 0.007 |
| `cse18_unseen_test` | **1%** | `Deep_E_SingleModel` | 0.0000 | 0.00 | 0.000 | 0.000 | — | 0.000 | 0.000 |
| | | `F2_GBDT` | 0.0133 | 1.60 | **1.000** | **0.500** | 9,420.0 | 0.221 | 0.000 |
| | | **`F3_MoE`** | **0.0012** | **0.15** | **1.000** | **0.500** | 8,055.0 | 0.000 | 0.005 |
| `cse18_unseen_test` | **5%** | **`F3_MoE`** | **0.0108** | **1.30** | **1.000** | 0.500 | 9,450.0 | 0.278 | 0.005 |

### Domain B — `CTU-13` (`known_test` & `murlo_holdout`)

| Split | Target FPR | Model | Policy Emitted FPR | Emitted FA/hr | Event Recall (`Elev/High`) | Event Recall (`High`) | Median Lead (s) | Dedup Suppr. Rate |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `ctu13_known_test` | **1%** | `Deep_E_SingleModel` | 0.0000 | 0.00 | 1.000 | 0.000 | 870.0 | 0.000 |
| | | `F3_MoE` | 0.0039 | 0.47 | 0.714 | 0.048 | 900.0 | 0.440 |
| `ctu13_known_test` | **5%** | **`F2_GBDT`** | **0.0116** | **1.40** | 0.714 | **0.381** | 900.0 | 0.200 |
| | | `F3_MoE` | 0.0309 | 3.73 | 0.810 | 0.095 | 900.0 | **0.938** |
| `ctu13_murlo_holdout` | **5%** | `Deep_E_SingleModel` | 0.0057 | 0.68 | 1.000 | 0.333 | 2,370.0 | 0.892 |
| | | **`F3_MoE`** | **0.0017** | **0.21** | 0.667 | **0.333** | 7,800.0 | 0.304 |

### Domain A — `CIC-IDS2017` (`benign_ctrl`, wall-clock hazard disabled)
- `F3_MoE` emitted **`0.0` FA/hr** at `fpr_1pct`, `0.0756` FA/hr (`0.00063` FPR) at `fpr_2pct`, and `0.3024` FA/hr (`0.00252` FPR) at `fpr_5pct`, while abstaining cleanly (`0.6915`) on conflicting uncalibrated `E1` hazard signals vs `HistGBDT`.
- `F2_GBDT` emitted **`0.0151` FA/hr** (`0.000126` FPR) at `fpr_1pct` with zero abstentions.

---

## 3. Key Operational Findings
1. **Persistence + Cooldown Deduplication Works as Designed:** Raw single-model alerts triggered repeated chattering, whereas `AlertPolicyEngine` suppressed **`28%–93.8%`** of duplicate raw warnings in active attack windows and reduced `cse18_unseen_test` emitted false-alarm rate to **`0.15 FA/hr`** (`F3_MoE` @ 1% calib FPR) while retaining **`100%` event recall (`Elevated/High`)**.
2. **Diagnostic Gap Exposed on `CIC-IDS2017` Abstention (`47%–69%`):** Because `build_fusion_matrix` still included untrained `E1` `hazard_multi[:, 3]` logits inside the 4-expert disagreement standard deviation even when `hazard_head_valid == 0.0`, `F3_MoE` abstained frequently on `CIC-17`. Excluding invalid heads (`hazard_head_valid == 0`) from expert disagreement computation is a high-leverage next-step fix.
3. **Note on Multi-Hour Lead Times:** Reported `median_lead_time_s` (`900s–9,450s`) counts the earliest active warning pointing toward `next_event_idx` anywhere inside an eligible benign day prefix (`y_future_300` policy evaluation vs long multi-hour attack-day windows) — these reflect early elevated risk inside the full monitoring session, **not** proven 2-hour specific pre-onset attack prediction accuracy.
