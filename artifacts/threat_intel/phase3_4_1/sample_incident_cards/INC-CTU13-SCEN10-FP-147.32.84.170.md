# Incident Card: `INC-CTU13-SCEN10-FP-147.32.84.170`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.170` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T12:26:29.146156+00:00` to `2011-08-18T12:31:29.146156+00:00`
- **Calibrated Score:** `27.5434` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `BENIGN (FP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `572181`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.4667 | 0.000 ± 0.100 | +4.7x | +26.2768 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.467 (benign median 0.000, +4.7 MADs) contributes Δscore=+26.2768 (INCREASES_RISK) |
| `host_iat_cv` | 1.3747 | 1.507 ± 0.808 | +0.2x | +5.9947 | `INCREASES_RISK` | Observed host_iat_cv=1.375 (benign median 1.507, -0.2 MADs) contributes Δscore=+5.9947 (INCREASES_RISK) |
| `pkts_per_sec` | 89.7827 | 3484.321 ± 5079.038 | +0.7x | +4.3262 | `INCREASES_RISK` | Observed pkts_per_sec=89.783 (benign median 3484.321, -0.7 MADs) contributes Δscore=+4.3262 (INCREASES_RISK) |
| `host_iat_mean` | 0.0029 | 0.001 ± 0.100 | 0.0x | -2.3339 | `DECREASES_RISK` | Observed host_iat_mean=0.003 (benign median 0.001, +0.0 MADs) contributes Δscore=-2.3339 (DECREASES_RISK) |
| `host_fanout_unique_dst` | 7.0000 | 6.000 ± 4.448 | +0.2x | +1.5153 | `INCREASES_RISK` | Observed host_fanout_unique_dst=7.000 (benign median 6.000, +0.2 MADs) contributes Δscore=+1.5153 (INCREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `NEW_ANOMALY`
- **Consecutive Anomalous Windows:** `1`
- **Recent Window Scores:** `[27.5434]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)