# Dataset Evidence Reconciliation (`5,000 / 10,000 / 1,860 / 1,050 / 810 / 600`)

```json
{
  "synthetic_episodes_unique": 5000,
  "synthetic_interventions_total": 10000,
  "synthetic_outcomes_total": 10000,
  "synthetic_no_action_controls": 5099,
  "synthetic_status_counts": {
    "NOT_RECOVERED": 7262,
    "ROLLED_BACK": 114,
    "PARTIALLY_RECOVERED": 1118,
    "SIMULATED_RECOVERY": 1132,
    "INCONCLUSIVE": 347,
    "RECOVERY_FAILED": 27
  },
  "fixture_episodes_unique": 600,
  "fixture_interventions_total": 1860,
  "fixture_outcomes_total": 1860,
  "fixture_evidence_breakdown": {
    "CONTROLLED_FIXTURE": 1050,
    "SYNTHETIC_SIMULATED": 810
  },
  "fixture_source_type_breakdown": {
    "DISPOSABLE_FIXTURE_FILE": 960,
    "DISPOSABLE_FIXTURE_SQLITE": 90,
    "DISPOSABLE_IN_MEMORY_SIM": 540,
    "DISPOSABLE_ADVISORY_SIM": 270
  },
  "fixture_math_check": "1050 + 810 = 1860",
  "fixture_status_counts": {
    "NOT_RECOVERED": 780,
    "RECOVERED_VERIFIED_FIXTURE": 300,
    "PARTIALLY_RECOVERED": 300,
    "INCONCLUSIVE": 210,
    "VERIFICATION_FAILED": 30,
    "SIMULATED_RECOVERY": 180,
    "ROLLED_BACK": 60
  },
  "fixture_no_action_controls": 600,
  "fixture_split_counts": {
    "train_eps": 324,
    "val_eps": 81,
    "cal_eps": 54,
    "test_eps": 81,
    "unseen_eps": 60,
    "cross_split_overlap": 0
  },
  "fixture_split_sum_check": "600 unique episode groups",
  "cross_split_overlap_syn": 0,
  "cross_split_overlap_fix": 0
}
```
