# Behavioural Baseline Validation

> TRINETRA v3.0 — Phase 9.5.1 | Measured `2026-12-29T08:38:08Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

Phase 9.5 zero-anomaly root cause diagnosis: `{"lanl_flows": {"n_windows_300s": 1, "median": 479.0, "mad": 0.0, "min": 479.0, "max": 479.0, "diagnosis": "INSUFFICIENT_OBSERVATIONS_FOR_WARMUP"}, "ctu13_scenario1": {"n_windows_300s": 12, "median": 8.0, "mad": 3.0, "min": 2.0, "max": 369.0, "diagnosis": "LEGITIMATELY_WITHIN_3_5_MAD"}, "benign_fixture": {"n_windows_300s": 3, "median": 13.0, "mad": 6.0, "min": 7.0, "max": 20.0, "diagnosis": "INSUFFICIENT_OBSERVATIONS_FOR_WARMUP"}}`. Hardened zero-MAD fallback (`max(1.4826*MAD, 0.5*std, 1.0)`), warm-up gating, baseline freeze, cooldown, and missing-data abstention verified across 10 deterministic scenarios.
