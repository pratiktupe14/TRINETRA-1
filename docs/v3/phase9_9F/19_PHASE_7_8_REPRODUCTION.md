# Phase 7.8 Reproduction

```json
{
  "records": 128,
  "reproduced": {
    "train_episodes": 40,
    "test_episodes": 24,
    "episode_overlap_count": 0,
    "train_records": 80,
    "test_records": 48,
    "b0_persistence": {
      "mae": 0.05469,
      "rmse": 0.23385
    },
    "b2_state_only_ablation": {
      "mae": 0.06649,
      "rmse": 0.18222
    },
    "b2_state_plus_action": {
      "mae": 0.00805,
      "rmse": 0.0625
    },
    "improvement_vs_persistence_pct": 85.27,
    "gpu_neural_candidates_status": "DEFERRED_RESOURCE_GATE (C_FREE < 15GB or RAM < 4GB)"
  }
}
```

Independently reproduced directly from `shield_rca.v2.action_world_model.lab.run_paired_experiments(n_seeds=8)` (`128` records).
