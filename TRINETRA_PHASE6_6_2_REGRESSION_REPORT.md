# TRINETRA Phase 6.6.2 — Regression, Environment & Integrity Report

---

## 1. Full Isolated Test Suite Execution

Executed in an isolated temporary SQLite environment (`TRINETRA_DB_PATH` & `TRINETRA_SHADOW_DB_PATH` redirected to `D:\TRINETRA\tmp\pytest_iso_662`) with `TRINETRA_CTU13_DIR=D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset`:

```text
pytest -q --basetemp=D:\TRINETRA\tmp\pytest_iso_662\tmp
546 passed, 42 warnings in 64.78s (0:01:04)
```

- **Passed:** `546` (`+6` over Phase 6.6.1 `540` baseline — `535` prior + `11` CTU-13 tests + `6` new Phase 6.6.2 tests; zero skipped).
- **Failed:** `0`.
- **Skipped:** `0` (`test_phase11b_ctu13_benchmark.py` `11/11` executed cleanly once `src/shield_rca/config_paths.py` resolved `D:\TRINETRA\file\CTU13\CTU13\CTU-13-Dataset` cleanly without skipped fallbacks).
- **Warnings:** `42` `UserWarning` notices inside existing `tests/test_real_data_benchmark.py` from `sklearn.linear_model._ridge`.

### New Phase 6.6.2 Test Coverage (`tests/test_phase6_6_2_corrective_intelligence.py`)
1. `test_training_to_inference_preprocessing_parity` — Numeric parity (`atol=1e-6`) vs `ResearchFeaturePreprocessorV2` on `E1_cic17_fusion`, `E2_domain_aware_joint_ep1`, and `E3_wbce_ctu13`.
2. `test_preprocessor_guards_missing_order_double_transform_and_no_refit` — Enforces abstention on missing artifacts, `FeatureOrderError`, `DoubleTransformationError`, and immutable normalization stats.
3. `test_zero_duration_and_extreme_flow_rate_stabilization` — Validates `1 us` experimental floor vs untouched legacy `canonical_vector`.
4. `test_independent_statistical_baseline_and_ipv6_ood_abstention` — Verifies non-aliased `IndependentStatisticalMonitor`, missing-timestamp `None` hazards, and IPv6/OOD abstention.
5. `test_microbatch_queue_overload_and_production_isolation` — Validates bounded `MAX_QUEUE`, micro-batch throughput, and `0.0` Production output change.
6. `test_phase6_6_2_api_guardian_and_compatibility_endpoints` — Verifies `/api/v1/shadow/registry`, `/api/v1/shadow/health`, and `401` operator token protection on mutating endpoints.

---

## 2. Startup Prerequisite Verification (`START_TRINETRA.bat -CheckOnly`)

```text
[OK] Local operator authorization token enforced (stored at artifacts/runtime_logs/.trinetra_operator_token).
[OK] Python verified: 3.12.10 (D:\TRINETRA\TRINETRA-main\.venv\Scripts\python.exe)
[OK] Core Python dependencies verified.
[OK] Node.js (v24.15.0) and frontend dependencies verified.
[OK] All 4 protected model/scaler checkpoints SHA-256 verified bit-identical.
[OK] Database verified: DB_OK version=2 incidents=257 tables=12 chain_valid=True
[OK] Datasets checked: synthetic_pcap=True cicids2017_zip=True cicids2018_dir=True ctu13_dir=True ctu13_zip=True
[OK] Ports 8000 and 5173 are available.
[OK] [CHECK_ONLY] All startup prerequisites satisfied. Exiting cleanly without spawning servers.
```

---

## 3. Protected Artifact Integrity Verification (9 / 9 Bit-Identical)

| Artifact Path | Expected & Verified SHA-256 | Status |
|---|---|---|
| `artifacts\incidents\cyberheal.db` | `487804D4D0B0FBD9CEB9B436137E838E5816B8F36458C660DF6DE7630114924E` | UNCHANGED |
| `artifacts\world_model\best_model.pt` | `78ED7A009373E6460F7416FD645E2060513AC165F6CFAD66244D4A519C2565A4` | UNCHANGED |
| `artifacts\world_model\state_scaler.joblib` | `05C489B7C02EC778657299F566E755C31A002B208FAB299EC8A1579F14D83952` | UNCHANGED |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\candidate_model.pt` | `77ECAC277112416EFBD44C810540644AB81E00E556DE1B57EFF5BC0897296592` | UNCHANGED |
| `artifacts\world_model\candidates\cic_ids2017\phase2_3_temporal_residual_corrected\state_scaler.joblib` | `91C97144E87E14522BCC74B832440A504A74D73DD96DD465703D35BA03BD361E` | UNCHANGED |
| `artifacts\world_model\candidates\candidate_d\D1_cicids2017\checkpoint_best.pt` | `E86C909AABB313E097580767A7F4BB48947C0F8B03D721D112DE49CA48C2A55B` | UNCHANGED |
| `artifacts\world_model\candidates\candidate_d\D2_cse_cicids2018\checkpoint_best.pt` | `CD83AF8F335AAE154364E1DF7B7FC5480E6CA4B01D1AFCE23A3D9E8B05F3C34F` | UNCHANGED |
| `artifacts\world_model\candidates\candidate_d\D3_joint_domain_a\checkpoint_best.pt` | `4BC157842AAEB181B2D5E2F19F7447AE5C77E7B19045B2552F29CAE89EFCBCFC` | UNCHANGED |
| `artifacts\world_model\candidates\candidate_d\D4_ctu13_domain_b\checkpoint_best.pt` | `5EE6BDC4334E64A445660D16B321D4CB35EE0240EB992F30E78B36A9BFDB6C05` | UNCHANGED |

Active Ports: `8000`, `4173`, `5173` confirmed free after validation.
