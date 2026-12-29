# Multi-Horizon Early Warning Methodology

- **Module:** `src/shield_rca/v3/predictive_world_model/early_warning_engine.py`
- **Causal cutoff:** Warnings at step `t` use only predictions/scores available at issuance time `t`.
- **Risk score:** L2 deviation from benign training center (`compute_state_risk_score`); explicitly labeled heuristic risk, **not** calibrated probability.
- **Anti-inflation episode matching:** Contiguous `label == 1` intervals extracted as episodes (`min_pre_context=8`). Cooldown deduplication (`cooldown_steps=5`). Maximum 1 matched warning per episode.
- **Time units:** Strictly reported as `window_step` — never converted to wall-clock seconds without a verified fixed sampling rate.
- **Safety:** `evidence_class="PREDICTED"`, `remediation_authorized=False`.
