# Incident Card: `INC-CTU13-SCEN11-TP`
**Domain:** `ArgusNetFlow_14D` | **Target Entity:** `147.32.84.191` | **Confidence:** `HIGH`

## 1. Incident Overview
- **Window Interval:** `2011-08-18T15:49:35.087798+00:00` to `2011-08-18T15:54:35.087798+00:00`
- **Calibrated Score:** `14.6423` (Threshold: `1.7284`)
- **Estimated Val FPR:** `1.00%`
- **Domain Guardrail:** `VALID_NATIVE_SURROGATE`
- **System Safety Mode:** `SAFE_MODE=True` (Dry-Run Only)
- **Ground Truth:** `MALICIOUS (TP)`
- **Programmatic Origin:** `generated_by_script=True` (Index: `83292`)

## 2. Top-5 Model-Grounded Quantitative Evidence Drivers
| Feature | Observed Value | Benign Ref | Deviation | Model Δscore | Direction | Evidence Detail |
|---|---|---|---|---|---|---|
| `host_unanswered_ratio` | 1.0000 | 0.000 ± 0.100 | +10.0x | +13.1138 | `INCREASES_RISK` | Observed host_unanswered_ratio=1.000 (benign median 0.000, +10.0 MADs) contributes Δscore=+13.1138 (INCREASES_RISK) |
| `host_iat_cv` | 353.2385 | 1.507 ± 0.808 | +50.0x | +9.9402 | `INCREASES_RISK` | Observed host_iat_cv=353.238 (benign median 1.507, +50.0 MADs) contributes Δscore=+9.9402 (INCREASES_RISK) |
| `host_fanout_unique_dst` | 1.0000 | 6.000 ± 4.448 | +1.1x | -7.6193 | `DECREASES_RISK` | Observed host_fanout_unique_dst=1.000 (benign median 6.000, -1.1 MADs) contributes Δscore=-7.6193 (DECREASES_RISK) |
| `pkts_per_sec` | 0.0200 | 3484.321 ± 5079.038 | +0.7x | +5.7114 | `INCREASES_RISK` | Observed pkts_per_sec=0.020 (benign median 3484.321, -0.7 MADs) contributes Δscore=+5.7114 (INCREASES_RISK) |
| `log_src_bytes` | 7.6653 | 4.407 ± 0.220 | +14.8x | -4.1245 | `DECREASES_RISK` | Observed log_src_bytes=7.665 (benign median 4.407, +14.8 MADs) contributes Δscore=-4.1245 (DECREASES_RISK) |

## 3. Temporal Progression Context
- **Entity Trajectory:** `ESCALATING`
- **Consecutive Anomalous Windows:** `2`
- **Recent Window Scores:** `[2.2069, 14.6423]`

## 4. Governance & Action Recommendation
- **Recommended Policy Action:** `TIER_2_SOC_ESCALATION_CONTAINMENT_PROPOSAL`
- **Execution Gate:** `SAFE_MODE=True` (Simulated Containment / Human Review Enforced)