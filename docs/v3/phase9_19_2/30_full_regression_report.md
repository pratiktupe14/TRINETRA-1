# Full Regression Report — Phase 9.19.2

## 1. Single-Pass Full Suite Execution

- Command: `.venv\Scripts\python.exe -m pytest -q` (with `PYTHONPATH=src;configs`)
- Collected: **811 tests** (`807` baseline from Phase 9.19.1 + `4` new tests in `tests/test_phase9_19_2_ui_integration.py`)
- Single-pass result: **`802 passed, 9 failed, 0 skipped, 0 warnings`**
- Duration: **`564.43s` (`0:09:24`)** pytest / **`574.77s`** total wrapper
- Exit code: `1` (due to the 2 fixed matrix-count assertions and 7 `PAUSED_RESOURCE_GUARD` safety-guard pauses below)

## 2. Failure Breakdown & Resolution

### A. Real Contract Mismatch (2 tests) — FIXED & RE-VERIFIED

Expanding Universal Viewer outputs in `src/shield_rca/v3/network_intelligence/universal_viewer.py` from 9 formats to 11 formats (`md` and `yaml` added; `ods` honestly reported `DEPENDENCY_MISSING`) grew the conversion matrix from `7 × 9 = 63` entries to `7 × 11 = 77` entries.

1. `tests/test_phase9_5_1_hardening.py::test_conversion_matrix_and_report_only_honesty` (`assert 77 == 63`)
2. `tests/test_phase9_5_1_hardening.py::test_phase9_5_1_api_opaque_export_and_download_auth` (`assert 77 == 63`)

**Fix applied:**
- Updated `universal_viewer.py` docstring to `11 output formats (..., MD, YAML)` and classified `md` as `REPORT_ONLY` (presentation table, not lossless typed interchange).
- Updated both assertions in `tests/test_phase9_5_1_hardening.py` to `7 * 11` (`77`) and added explicit checks for `("csv", "md") == "REPORT_ONLY"` and `("csv", "yaml")`.

**Targeted re-verification:**
- Command: `pytest -q tests/test_phase9_5_1_hardening.py tests/test_phase9_19_2_ui_integration.py`
- Result: **`11 passed in 18.73s, 0 warnings`** (exit code `0`)

### B. Resource Guard Pauses (7 tests) — `BLOCKED_RESOURCE` (Not Bypassed)

Measured host free physical RAM at completion: **`1.67 GB`** (post-targeted-run: **`1.87 GB`**) out of `15.71 GB` total (`< 2.0 GB` resource guard threshold; top processes: `pyrefly` `1782.7 MB`, `MsMpEng` `1575 MB`, `chrome` `699.3 MB`). Personal applications and Windows security services were left untouched, and resource guards were **not** bypassed.

1. `tests/test_phase6_5_shadow_and_faults.py::test_shadow_service_default_disabled_and_lifecycle` (`PAUSED_RESOURCE_GUARD`)
2. `tests/test_phase6_5_shadow_and_faults.py::test_fault_injection_suite_17_cases` (`PAUSED_RESOURCE_GUARD`)
3. `tests/test_phase6_5_shadow_and_faults.py::test_shadow_apis_auth_and_endpoints` (`PAUSED_RESOURCE_GUARD`)
4. `tests/test_phase6_6_2_corrective_intelligence.py::test_preprocessor_guards_missing_order_double_transform_and_no_refit` (`PAUSED_RESOURCE_GUARD`)
5. `tests/test_phase6_6_2_corrective_intelligence.py::test_independent_statistical_baseline_and_ipv6_ood_abstention` (`PAUSED_RESOURCE_GUARD`)
6. `tests/test_phase6_6_2_corrective_intelligence.py::test_microbatch_queue_overload_and_production_isolation` (`completed_predictions: 0 == 48` while guard paused)
7. `tests/test_phase6_6_live_monitoring.py::test_live_280d_shadow_no_wallclock_hazard_and_prod_invariance` (`PAUSED_RESOURCE_GUARD`)

## 3. Reconciled Status & Honesty Note

- Combined verified status across the working tree (single-pass full run + targeted re-run): **`804 passed`**, **`7 BLOCKED_RESOURCE`**, **`0 code regressions`**, **`0 skipped`**, **`0 warnings`**.
- The full 811-test suite was **not** re-run a second time after the 2-file `universal_viewer.py` / `test_phase9_5_1_hardening.py` edit; a fresh single-pass green `811/811` requires re-running once `>= 2.0 GB` physical RAM is free.

## 4. Protected Artifact Integrity (Post-Pytest)

- `verify_protected_artifacts()`: **`9/9` matched (`ok: true`)**
  - `artifacts/world_model/best_model.pt` — `78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4`
  - `artifacts/world_model/state_scaler.joblib` — `05c489b7c02ec778657299f566e755c31a002b208fab299ec8a1579f14d83952`
  - `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` — `77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592`
  - `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` — `91c97144e87e14522bcc74b832440a504a74d73dd96dd465703d35ba03bd361e`
  - `artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt` — `e86c909aabb313e097580767a7f4bb48947c0f8b03d721d112de49ca48c2a55b`
  - `artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt` — `cd83af8f335aae154364e1df7b7fc5480e6ca4b01d1afce23a3d9e8b05f3c34f`
  - `artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt` — `4bc157842aaeb181b2d5e2f19f7447ae5c77e7b19045b2552f29cae89efcbcfc`
  - `artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt` — `5ee6bdc4334e64a445660d16b321d4cb35ee0240eb992f30e78b36a9bfdb6c05`
  - `artifacts/incidents/cyberheal.db` — `8ad92e2b97727dd7867301d831c81823b65fee1e25691ac9d1a68e394c170d72`
