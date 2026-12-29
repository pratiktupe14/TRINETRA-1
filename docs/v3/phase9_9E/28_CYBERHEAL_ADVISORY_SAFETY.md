# CyberHeal 14-Role Advisory Packet Safety

```json
{
  "advisory_id": "chadv_5ad642388868",
  "warning_id": "wrn_5004a6eabc4f",
  "model_id": "WM_N4_LSTM_K10",
  "forecast_horizon_steps": 10,
  "predicted_risk": 1.862679,
  "uncertainty": 0.456377,
  "evidence_class": "PREDICTED",
  "explanation": "Largest projected state shift in bwd_pkt_len_min_last (delta=-0.772, 1.47% share); statistical forecast only, not root-cause proof.",
  "canonical_roles_count": 14,
  "recommended_defensive_review": "Inspect authorized telemetry before escalating; do NOT act solely on forecast score.",
  "required_verification": "Independent OBSERVED telemetry corroboration required.",
  "rollback_considerations": "Advisory-only; zero automated changes executed.",
  "guardian_required": true,
  "remediation_authorized": false,
  "host_execution_enabled": false,
  "account_mutation_enabled": false,
  "auto_retrain_enabled": false,
  "created_at": "2026-12-29T13:34:56Z"
}
```

- `canonical_roles_count`: `14`
- `guardian_required`: `True`
- `remediation_authorized`: `False`
- `host_execution_enabled`: `False`
- `account_mutation_enabled`: `False`
- `auto_retrain_enabled`: `False`
