# Forecast Horizon vs Warning Lookahead & Lead-Time Reconciliation

```json
[
  {
    "episode_id": "ep_fri_001",
    "episode_start_step": 1887,
    "warning_issued_step": null,
    "reported_lead_steps": null,
    "within_strict_K10_horizon": false,
    "within_separate_tol30_window": false,
    "explanation": "No pre-onset warning emitted inside [1857, 1887)."
  },
  {
    "episode_id": "ep_fri_002",
    "episode_start_step": 2253,
    "warning_issued_step": 2225,
    "warning_forecast_interval": [
      2226,
      2235
    ],
    "reported_lead_steps": 28,
    "within_strict_K10_horizon": false,
    "within_separate_tol30_window": true,
    "explanation": "Issued at step 2225 targeting [2226, 2235], missing onset 2253 by 18 steps; counted early in 9.9E ONLY because pre_onset_window=30 > K=10."
  }
]
```

**Policy rule enacted:** A warning issued at step `t` with forecast horizon `K=10` covers `(t, t+10]`. Matching against `tol=30` is a **separate long-range tolerance policy** and must NEVER be reported as strict `K=10` horizon accuracy.
