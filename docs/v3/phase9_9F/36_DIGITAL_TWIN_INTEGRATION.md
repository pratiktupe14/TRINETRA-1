# Recovery Digital Twin Integration

```json
{
  "snapshot_id": "rtwin_c3d767a5a729e5",
  "schema_version": "recovery-twin-v3.9f",
  "scenario_id": "F05",
  "candidate_action": "RESTORE_FIXTURE_BACKUP",
  "observed_state": {
    "evidence_class": "CONTROLLED_FIXTURE",
    "health": 0.3,
    "availability": 0.4
  },
  "no_action_timeline": {
    "evidence_class": "SIMULATED_NO_ACTION",
    "health": 0.3,
    "availability": 0.4
  },
  "intervention_timeline": {
    "evidence_class": "CONTROLLED_FIXTURE",
    "health": 0.96,
    "availability": 0.98
  },
  "overwrites_observed_state": false,
  "created_at": "2026-12-29T14:55:33Z"
}
```

`overwrites_observed_state=False` strictly enforced.
