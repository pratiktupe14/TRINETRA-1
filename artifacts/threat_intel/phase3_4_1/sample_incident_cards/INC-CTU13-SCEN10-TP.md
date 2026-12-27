# Incident Card: `INC-CTU13-SCEN10-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.209` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T14:56:29.146156+00:00` to `2011-08-18T15:01:29.146156+00:00`
- **Calibrated Score:** `29.8891` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `1283042`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 0.8000 | 0.000 ± 0.100 | +8.0x | +25.3779 | `INCREASES_RISK` | Observed host_unanswered_ratio=0.800 (benign median 0.000, +8.0 MADs) contributes Δscore=+25.3779 (INCREASES_RISK) |
| `host_iat_cv` | -61.0448 | 1.507 ± 0.808 | +50.0x | +2.0378 | `INCREASES_RISK` | Observed host_iat_cv=-61.045 (benign median 1.507, -50.0 MADs) contributes Δscore=+2.0378 (INCREASES_RISK) |
| `pkts_per_sec` | 0.6728 | 3484.321 ± 5079.038 | +0.7x | +0.4610 | `INCREASES_RISK` | Observed pkts_per_sec=0.673 (benign median 3484.321, -0.7 MADs) contributes Δscore=+0.4610 (INCREASES_RISK) |
| `host_iat_mean` | -0.0068 | 0.001 ± 0.100 | +0.1x | +0.1635 | `INCREASES_RISK` | Observed host_iat_mean=-0.007 (benign median 0.001, -0.1 MADs) contributes Δscore=+0.1635 (INCREASES_RISK) |
| `log_dst_bytes` | 0.0000 | 5.298 ± 0.729 | +7.3x | -0.1603 | `DECREASES_RISK` | Observed log_dst_bytes=0.000 (benign median 5.298, -7.3 MADs) contributes Δscore=-0.1603 (DECREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `10`
- **Recent Window Scores:** `[2.9042, 4.8632, 0.4994, 0.9366, 1.0794, 17.7326, 18.6395, 10.0597, 15.5019, 6.1262, 1.5089, 1.5315, 1.5563, 1.4961, 0.6932, 23.2784, 15.4176, 29.8891]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_3_SIMULATED_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)