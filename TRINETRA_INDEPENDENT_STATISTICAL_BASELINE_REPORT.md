# TRINETRA Phase 6.6.2 — Independent Statistical Baseline Report

**Module:** `src/shield_rca/world_model/statistical_baseline.py` (`IndependentStatisticalMonitor`)

---

## 1. Deficiency in Phase 6.6.1

In Phase 6.6.1, `ShadowIntelligenceService.evaluate_sync` copied `stat_p = curr_prob` directly from the experimental neural classifier instead of running an independent statistical detector. As a result:

- Neural saturation (`curr_prob = 0.9328`) automatically fabricated `statistical_anomaly_prob = 0.9328`.
- Model-versus-statistics disagreement (`|curr_prob - stat_score|`) collapsed toward zero and could not detect OOD saturation.

---

## 2. Independent Causal EWMA + Robust MAD Design

Implemented `IndependentStatisticalMonitor` with strictly **non-probabilistic, non-neural** session-local baseline statistics:

- **Warmup Baseline (`warmup_windows = 12`):** Accumulates running per-dimension median and MAD (with IQR/std floor) over valid finite session states before locking normal reference dispersion.
- **Causal Online Updates:** Tracks per-dimension EWMA (`alpha = 0.15`) and clipped robust z-scores (`[-12, 12]`) using only past/current session observations (zero future leakage, bounded per-session state memory).
- **Anomaly Score Formula:** Combines RMS z-deviation across active dimensions with fraction of dimensions exceeding `|z| > 3.0`, mapped smoothly via `tanh`/rational saturation into `[0.0, 1.0)` with explicit flag `is_calibrated_probability = False`.
- **Per-Group Attribution:** Computes independent z-drift across the 5 canonical groups (`continuous:150`, `flags:48`, `shape:66`, `endpoints:6`, `macro:10`).

---

## 3. Observed Separation Results

### Labeled & Live Diagnostic Validation
- **811 Recorded Consumer Wi-Fi States (`MON-6C84784925`):**
  - Before (Phase 6.6.1 aliased): `stat_anomaly == curr_prob == 0.9328`
  - After (Phase 6.6.2 independent): `statistical_anomaly_mean = 0.5412`, `curr_prob_mean = 0.4617`, `model_disagreement_mean = 0.2335`
- **Frontend Evidence Separation (`ThreatIntelligencePage` -> `Shadow Probabilities & Disagreement (P6.5)`):** Dedicated columns display `Stat Anomaly (Non-Prob)`, `Exp Neural Prob (Unpromoted)`, `Future Prob (30–300s)`, `Reliability / Disagree`, and `Gate Decision` separately so statistical excursions are never presented as confirmed cyberattacks or calibrated probabilities.
- **Verified Unit Tests:** `test_independent_statistical_baseline_and_ipv6_ood_abstention` confirms non-aliasing (`stat_score != curr_prob`), warmup tracking, and disagreement reporting under synthetic OOD bursts.
