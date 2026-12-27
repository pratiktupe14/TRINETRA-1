# TRINETRA Phase 6.8.1 — Adaptive Recommendation & Effectiveness Report

**Date:** 2026-12-18  
**Component:** `src/shield_rca/cyberheal/recommendation_registry.py` (`AdaptiveRecommendationEngine`, `RecommendationRegistry`)

---

## 1. Segmented Effectiveness & Wilson Uncertainty (`TRINETRA_RESPONSE_EFFECTIVENESS_ANALYSIS.csv`)

Across `202` eligible backfilled experiences (`55` ineligible/unverified excluded cleanly) from the `257`-incident workspace:

| Environment | Incident Type | Action | Samples (`n`) | Verified (`%`) | Wilson 95% CI | Rollbacks | Insufficient Diagnosis | Mean TRR |
|---|---|---|---:|---:|---|---:|---:|---:|
| `SIMULATED` | `PREDICTIVE` | `BLOCK_IP` | `92` | `22.83%` | `[0.1544, 0.3239]` | `0` | `47` | `0.1826` |
| `SIMULATED` | `PREDICTIVE` | `MONITOR_TELEMETRY` | `93` | `17.20%` | `[0.1088, 0.2613]` | `2` | `71` | `0.1548` |
| `SIMULATED` | `PREDICTIVE` | `RESTART_SERVICE` | `8` | `0.00%` | `[0.0000, 0.3244]` | `0` | `8` | `0.0000` |
| `SIMULATED` | `PREDICTIVE_CORRELATED` | `MONITOR_TELEMETRY` | `6` | `0.00%` | `[0.0000, 0.3903]` | `0` | `6` | `0.0000` |
| `SIMULATED` | `REACTIVE` | `QUARANTINE_SERVICE` | `3` | `0.00%` | `[0.0000, 0.5615]` | `0` | `0` (`3` Guardian-blocked) | `0.0000` |

> [!IMPORTANT]
> Honest Selection-Bias & Sample Disclosure: Historical simulation records heavily reflect negative/Guardian-vetoed/low-evidence stress tests rather than routine benign traffic (`insufficient_evidence_count = 47–71`). Groups with `n < 3` are automatically flagged `low_sample_uncertainty = True`.

---

## 2. Generated Advisory Recommendations (`4` Initial)

`AdaptiveRecommendationEngine` synthesized `4` evidence-referenced advisory recommendations in `PENDING_REVIEW` state covering high failure/verification-gap patterns (`BLOCK_IP`, `MONITOR_TELEMETRY`, `RESTART_SERVICE`) and telemetry corroboration enrichment, each carrying Wilson confidence bounds, rollback instructions (`Withdraw`), and strict `advisory_only = True` / `can_auto_execute = False` locks.

![Effectiveness by Action and Environment](file:///D:/TRINETRA/TRINETRA-main/artifacts/phase6_8_1_charts/01_effectiveness_by_action_environment.png)
