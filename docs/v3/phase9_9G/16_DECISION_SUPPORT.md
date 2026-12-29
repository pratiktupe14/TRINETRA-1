# Unified Decision Support Packets

```json
[
  {
    "packet_id": "dpkt_2f4a651b807a",
    "prediction_id": "pred_nom_01",
    "evidence_class": "PREDICTED",
    "promoted_to_observed": false,
    "decision_status": "OBSERVE",
    "rationale": "Within nominal uncertainty; continue passive observation.",
    "candidate_actions": [
      "NO_ACTION",
      "OBSERVE"
    ],
    "missing_evidence": [],
    "calibration_status": "MULTI_DAY_PLATT",
    "distribution_status": "IN_DISTRIBUTION",
    "what_happened": "Signal from PREDICTIVE_WORLD_MODEL (wm_n4_lstm_s42).",
    "what_may_happen_next": "Projected risk 0.22 over 10 window_step.",
    "guardian_required": true,
    "host_execution_enabled": false,
    "verification_required": "Independent OBSERVED telemetry corroboration mandatory.",
    "rollback_note": "Advisory-only; zero automated host changes."
  },
  {
    "packet_id": "dpkt_4b9415ea86a7",
    "prediction_id": "pred_shift_02",
    "evidence_class": "PREDICTED",
    "promoted_to_observed": false,
    "decision_status": "ABSTAINED",
    "rationale": "Distribution status=SEVERE_SHIFT; human review required.",
    "candidate_actions": [
      "NO_ACTION",
      "REQUEST_HUMAN_REVIEW"
    ],
    "missing_evidence": [],
    "calibration_status": "UNCALIBRATED",
    "distribution_status": "SEVERE_SHIFT",
    "what_happened": "Signal from PREDICTIVE_WORLD_MODEL (wm_n6_xfmr_s42).",
    "what_may_happen_next": "Projected risk 0.81 over 10 window_step.",
    "guardian_required": true,
    "host_execution_enabled": false,
    "verification_required": "Independent OBSERVED telemetry corroboration mandatory.",
    "rollback_note": "Advisory-only; zero automated host changes."
  },
  {
    "packet_id": "dpkt_f18e8f7b091f",
    "prediction_id": "pred_exp_03",
    "evidence_class": "PREDICTED",
    "promoted_to_observed": false,
    "decision_status": "ABSTAINED",
    "rationale": "Prediction expired; refusing stale advisory.",
    "candidate_actions": [
      "NO_ACTION",
      "RESTORE_FIXTURE_BACKUP"
    ],
    "missing_evidence": [],
    "calibration_status": "FIXTURE_EVALUATED",
    "distribution_status": "IN_DISTRIBUTION",
    "what_happened": "Signal from ACTION_CONDITIONED_WM (ac_n4_lstm_s42).",
    "what_may_happen_next": "Projected risk 0.65 over 1 window_step.",
    "guardian_required": true,
    "host_execution_enabled": false,
    "verification_required": "Independent OBSERVED telemetry corroboration mandatory.",
    "rollback_note": "Advisory-only; zero automated host changes."
  },
  {
    "packet_id": "dpkt_471ddfc0f2e8",
    "prediction_id": "pred_high_04",
    "evidence_class": "PREDICTED",
    "promoted_to_observed": false,
    "decision_status": "GUARDIAN_REQUIRED",
    "rationale": "Elevated risk estimate; Guardian policy review mandatory before any action.",
    "candidate_actions": [
      "NO_ACTION",
      "RESTORE_FIXTURE_BACKUP",
      "VERIFY_INTEGRITY"
    ],
    "missing_evidence": [],
    "calibration_status": "FIXTURE_EVALUATED",
    "distribution_status": "IN_DISTRIBUTION",
    "what_happened": "Signal from ACTION_CONDITIONED_WM (ac_b4_rf).",
    "what_may_happen_next": "Projected risk 0.88 over 1 window_step.",
    "guardian_required": true,
    "host_execution_enabled": false,
    "verification_required": "Independent OBSERVED telemetry corroboration mandatory.",
    "rollback_note": "Advisory-only; zero automated host changes."
  }
]
```
