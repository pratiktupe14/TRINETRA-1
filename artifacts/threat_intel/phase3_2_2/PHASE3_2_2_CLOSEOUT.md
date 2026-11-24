# TRINETRA — PHASE 3.2.2 CLOSEOUT VERIFICATION REPORT
## Final Forensic Audit, Full Regression Suite & Negative Controls Verification

**Project:** TRINETRA — Predictive Autonomous Cyber Defence & Self-Healing System  
**SIH Problem Statement:** SIH26153 — AI-Based Network Attack Forecasting from Network Traffic Data  
**Phase:** 3.2.2 Closeout Verification  
**Mode:** Strict Read-Only Verification + Full Regression (`SAFE_MODE=True`)  
**Date:** 2026-11-25  

---

## 1. Git Diff & Workspace Cleanliness

### Git Status Output (`git status --short`):
```text
 M src/shield_rca/evaluation/ctu13_adapter.py
 M src/shield_rca/evaluation/inference_runner.py
 M src/shield_rca/evaluation/metric_engine.py
 M src/shield_rca/evaluation/schema_registry.py
 M src/shield_rca/evaluation/schema_validator.py
 M src/shield_rca/threat_intel/temporal_engine.py
?? artifacts/threat_intel/phase3_2_2/
?? scripts/run_phase3_2_2_benchmark.py
?? tests/test_temporal_scale_invariance.py
```

### Git Diff Statistics (`git diff --stat`):
```text
 src/shield_rca/evaluation/ctu13_adapter.py     |  24 +--
 src/shield_rca/evaluation/inference_runner.py  | 218 +++++++++++++++----------
 src/shield_rca/evaluation/metric_engine.py     |  25 +++
 src/shield_rca/evaluation/schema_registry.py   |   4 +-
 src/shield_rca/evaluation/schema_validator.py  |   8 +-
 src/shield_rca/threat_intel/temporal_engine.py | 104 ++++++++++++
 6 files changed, 271 insertions(+), 112 deletions(-)
```

### Checkpoint SHA-256 Hashes:
```text
Algorithm : SHA256
Hash      : 78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4
Path      : D:\TRINETRA\TRINETRA-main\artifacts\world_model\best_model.pt
Status    : MATCH (100% BIT-IDENTICAL)

Algorithm : SHA256
Hash      : 77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592
Path      : D:\TRINETRA\TRINETRA-main\artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt
Status    : MATCH (100% BIT-IDENTICAL)

Algorithm : SHA256
Hash      : 91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E
Path      : D:\TRINETRA\TRINETRA-main\artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib
Status    : MATCH (100% BIT-IDENTICAL)
```

---

## 2. Full Regression Suite Results (`pytest -q --tb=short`)

### Raw Summary Output:
```text
427 passed, 3 skipped, 107 warnings in 399.89s (0:06:39)
```

### Breakdown:
- **Total Passed:** 427
- **Total Failed:** 0
- **Total Skipped:** 3 (`test_live_monitoring_phase2.py` / network interface capture tests requiring admin privileges)
- **Warning Categories (107 total):**
  - **42 warnings:** `sklearn.linear_model._ridge.py` — Singular matrix in solving dual problem (least-squares fallback in baseline test)
  - **57 warnings:** `configs/api/tracing.py` — DeprecationWarning: `datetime.utcnow()` is deprecated
  - **4 warnings:** `configs/api/main.py` & FastAPI — DeprecationWarning: `on_event("startup")` lifespan handlers
  - **2 warnings:** `configs/api/predict_routes.py` — StarletteDeprecationWarning: `HTTP_422_UNPROCESSABLE_ENTITY`
  - **1 warning:** `omium/config.py` — PydanticDeprecatedSince20: class-based `config` deprecated
  - **1 warning:** `scapy/layers/tls/crypto/groups.py` — CryptographyDeprecationWarning: Diffie-Hellman over finite fields (FFDH)

---

## 3. Negative Controls Verification & Additional Baselines

### Audit of Pre-existing Controls:
An inspection of `artifacts/threat_intel/phase3_2_2/NEGATIVE_CONTROLS_REPORT.csv` and `PHASE3_2_2_REVIEW_BUNDLE.md` confirms that only **Label-Permutation** negative controls (100 iterations) were previously executed.
`Shuffled-Feature Control`, `Timestamp-Only Baseline`, and `Row-Index-Only Baseline` were **omitted** from the initial Phase 3.2.2 report.

### Execution of Omitted Negative Controls:
All three controls were executed strictly read-only against the saved Phase 3.2.2 splits without altering `src/`. The results are saved to `artifacts/threat_intel/phase3_2_2/ADDITIONAL_CONTROLS.csv`.

| Session | Control_Type | Configuration | Samples | Attacks | Prevalence | ROC_AUC | PR_AUC | Recall@1%FPR | Val_Calibrated_Recall | Val_Calibrated_FPR | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Friday-Morning (Botnet) | Timestamp-Only Baseline | Timestamp Progression | 3,822 | 403 | 10.544% | 0.6513 | 0.2143 | 4.71% | 4.71% | 0.610% | PASS (NO TEMPORAL CONPOUNDING) |
| Friday-Morning (Botnet) | Row-Index-Only Baseline | Sequential Row Index | 3,822 | 403 | 10.544% | 0.6513 | 0.2143 | 4.71% | 4.71% | 0.580% | PASS (NO INDEX LEAKAGE) |
| Friday-Morning (Botnet) | Shuffled-Feature Control | Config 1: World Model Only | 3,822 | 403 | 10.544% | 0.5003 | 0.1119 | 0.99% | 0.00% | 0.000% | PASS (COLLAPSED TO CHANCE) |
| Friday-Morning (Botnet) | Shuffled-Feature Control | Config 4: Adaptive Baseline Only | 3,822 | 403 | 10.544% | 0.5251 | 0.1132 | 0.74% | 0.00% | 0.000% | PASS (COLLAPSED TO CHANCE) |
| Friday-Morning (Botnet) | Shuffled-Feature Control | Config 8: Full Research Correlation | 3,822 | 403 | 10.544% | 0.5014 | 0.1058 | 0.50% | 0.00% | 0.090% | PASS (COLLAPSED TO CHANCE) |
| Friday-Morning (Botnet) | Shuffled-Feature Control | Config 10: Simple Statistical Baseline | 3,822 | 403 | 10.544% | 0.5011 | 0.1126 | 1.24% | 0.25% | 0.000% | PASS (COLLAPSED TO CHANCE) |
| Thursday-Infil (Infiltration) | Timestamp-Only Baseline | Timestamp Progression | 22,860 | 70 | 0.306% | 0.2852 | 0.0020 | 0.00% | 0.00% | 0.940% | WARNING (TEMPORALLY CONPOUNDED) |
| Thursday-Infil (Infiltration) | Row-Index-Only Baseline | Sequential Row Index | 22,860 | 70 | 0.306% | 0.2852 | 0.0020 | 0.00% | 0.00% | 1.000% | WARNING (INDEX CONPOUNDED) |
| Thursday-Infil (Infiltration) | Shuffled-Feature Control | Config 1: World Model Only | 22,860 | 70 | 0.306% | 0.5026 | 0.0104 | 1.43% | 1.43% | 0.050% | PASS (COLLAPSED TO CHANCE) |
| Thursday-Infil (Infiltration) | Shuffled-Feature Control | Config 4: Adaptive Baseline Only | 22,860 | 70 | 0.306% | 0.4448 | 0.0026 | 0.00% | 0.00% | 0.000% | PASS (COLLAPSED TO CHANCE) |
| Thursday-Infil (Infiltration) | Shuffled-Feature Control | Config 8: Full Research Correlation | 22,860 | 70 | 0.306% | 0.4771 | 0.0029 | 0.00% | 0.00% | 0.010% | PASS (COLLAPSED TO CHANCE) |
| Thursday-Infil (Infiltration) | Shuffled-Feature Control | Config 10: Simple Statistical Baseline | 22,860 | 70 | 0.306% | 0.4870 | 0.0030 | 0.00% | 4.29% | 4.500% | PASS (COLLAPSED TO CHANCE) |

---

## 4. Complete Un-Cherry-Picked CTU-13 Benchmark Table

The following table summarizes all 4 evaluated scenarios (Scenarios 5, 10, 11, and 12) across both evaluation protocols (`Protocol A: Botnet vs Normal` and `Protocol B: Botnet vs Normal+Background`) for all target configurations (Config 3, 4, 8, 10):

| Scenario | Protocol | Config | ROC-AUC | PR-AUC | Prevalence | Recall@1%FPR | Val-Calibrated Recall | Val-Calibrated FPR |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Scenario 5 | Botnet vs Normal | Config 3: Temporal Signal Only | 0.1001 | 0.6337 | 80.531% | 0.00% | 1.10% | 18.182% |
| Scenario 5 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 0.7393 | 0.8897 | 80.531% | 9.89% | 5.49% | 0.000% |
| Scenario 5 | Botnet vs Normal | Config 8: Full Research Correlation | 0.5000 | 0.8053 | 80.531% | 0.00% | 0.00% | 0.000% |
| Scenario 5 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 0.7318 | 0.8705 | 80.531% | 1.10% | 1.10% | 9.091% |
| Scenario 5 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 0.5144 | 0.1883 | 18.283% | 0.42% | 0.42% | 0.424% |
| Scenario 5 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 0.4930 | 0.1763 | 18.283% | 0.21% | 0.00% | 0.000% |
| Scenario 5 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.5000 | 0.1828 | 18.283% | 0.00% | 0.00% | 0.000% |
| Scenario 5 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 0.4714 | 0.1744 | 18.283% | 0.42% | 0.42% | 1.036% |
| Scenario 11 | Botnet vs Normal | Config 3: Temporal Signal Only | 0.4774 | 0.8495 | 84.931% | 0.00% | 1.08% | 6.061% |
| Scenario 11 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 0.0699 | 0.7248 | 84.931% | 6.99% | 1.08% | 0.000% |
| Scenario 11 | Botnet vs Normal | Config 8: Full Research Correlation | 0.5000 | 0.8493 | 84.931% | 0.00% | 0.00% | 0.000% |
| Scenario 11 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 0.0380 | 0.6780 | 84.931% | 0.00% | 0.54% | 6.061% |
| Scenario 11 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 0.4914 | 0.4814 | 47.903% | 1.07% | 2.92% | 2.147% |
| Scenario 11 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 0.9234 | 0.9434 | 47.903% | 68.58% | 64.69% | 0.089% |
| Scenario 11 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.5000 | 0.4790 | 47.903% | 0.00% | 0.00% | 0.000% |
| Scenario 11 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 0.9815 | 0.9844 | 47.903% | 88.23% | 82.39% | 0.089% |
| Scenario 12 | Botnet vs Normal | Config 3: Temporal Signal Only | 0.2311 | 0.4010 | 55.102% | 0.00% | 0.93% | 6.818% |
| Scenario 12 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 0.6102 | 0.6347 | 55.102% | 4.63% | 0.00% | 0.000% |
| Scenario 12 | Botnet vs Normal | Config 8: Full Research Correlation | 0.5000 | 0.5510 | 55.102% | 0.00% | 0.00% | 0.000% |
| Scenario 12 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 0.4280 | 0.4939 | 55.102% | 1.85% | 1.85% | 1.136% |
| Scenario 12 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 0.5013 | 0.0585 | 5.145% | 2.09% | 2.09% | 0.923% |
| Scenario 12 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 0.4952 | 0.0522 | 5.145% | 0.60% | 0.00% | 0.308% |
| Scenario 12 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.5000 | 0.0515 | 5.145% | 0.00% | 0.00% | 0.000% |
| Scenario 12 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 0.4256 | 0.0427 | 5.145% | 0.30% | 0.60% | 1.360% |
| Scenario 10 | Botnet vs Normal | Config 3: Temporal Signal Only | 0.6429 | 0.2361 | 12.500% | 0.00% | 0.00% | 14.286% |
| Scenario 10 | Botnet vs Normal | Config 4: Adaptive Baseline Only | 0.9286 | 0.7500 | 12.500% | 50.00% | 50.00% | 0.000% |
| Scenario 10 | Botnet vs Normal | Config 8: Full Research Correlation | 0.5000 | 0.1250 | 12.500% | 0.00% | 0.00% | 0.000% |
| Scenario 10 | Botnet vs Normal | Config 10: Simple Statistical Baseline | 0.8214 | 0.4167 | 12.500% | 0.00% | 0.00% | 0.000% |
| Scenario 10 | Botnet vs Normal+Background | Config 3: Temporal Signal Only | 0.5619 | 0.0043 | 0.300% | 0.00% | 0.00% | 0.502% |
| Scenario 10 | Botnet vs Normal+Background | Config 4: Adaptive Baseline Only | 0.1836 | 0.0020 | 0.300% | 0.00% | 0.00% | 0.401% |
| Scenario 10 | Botnet vs Normal+Background | Config 8: Full Research Correlation | 0.5000 | 0.0030 | 0.300% | 0.00% | 0.00% | 0.000% |
| Scenario 10 | Botnet vs Normal+Background | Config 10: Simple Statistical Baseline | 0.2177 | 0.0021 | 0.300% | 0.00% | 0.00% | 3.761% |
