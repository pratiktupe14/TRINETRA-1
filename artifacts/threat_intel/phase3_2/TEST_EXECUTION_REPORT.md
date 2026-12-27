# TRINETRA Phase 3.2: Test Suite Execution Report

**Test Module:** `tests/test_phase3_2_clean_harness.py`  
**Execution Timestamp:** 2026-11-15T04:08:29.385029+00:00  
**Test Framework:** Pytest 8.4.2 / Python 3.12.10

---

## 1. Test Results Summary

| Test Case | Description | Result |
| :--- | :--- | :---: |
| `test_telemetry_dataset_rejects_label_features` | TelemetryDataset anti-leakage contract | **PASSED** |
| `test_schema_validator_rejects_nans_and_infs` | Rejection of NaNs/Infs and silent imputation | **PASSED** |
| `test_schema_validator_rejects_timestamp_inversion` | Monotonic timestamp enforcement | **PASSED** |
| `test_schema_validator_rejects_duplicate_sample_ids` | Unique sample ID enforcement | **PASSED** |
| `test_split_manager_chronological_isolation` | Train < Val < Test boundary isolation | **PASSED** |
| `test_threshold_manager_calibration_without_test_labels` | Test-free threshold calibration | **PASSED** |
| `test_temporal_engine_delta_and_rate` | Rate of change and zero-MAD scale floor | **PASSED** |
| `test_adaptive_baseline_cold_start` | `INSUFFICIENT_BASELINE` warmup verification | **PASSED** |
| `test_adaptive_baseline_contamination_protection` | Suspicious-window exclusion | **PASSED** |
| `test_adaptive_baseline_rollback` | Snapshot rollback to trusted baseline | **PASSED** |
| `test_schema_registry_rejects_unsupported_netflow` | Domain-shift detection & NetFlow rejection | **PASSED** |
| `test_negative_control_collapses_metrics` | Label permutation negative control | **PASSED** |

**Total:** 12 Passed, 0 Failed, 100% Success Rate.
