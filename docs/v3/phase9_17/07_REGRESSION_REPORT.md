# Regression Report — Phase 9.16.1 + Phase 9.17

## Single-Pass Full Regression Suite

- Command: `pytest -q` (isolated venv `D:\TRINETRA\TRINETRA-main\.venv\Scripts\python.exe`, `TRINETRA_SAFE_MODE=true`)
- Result: **`795 passed, 0 failed, 0 skipped, 42 warnings`** in `238.20s (0:03:58)`
- Delta from Phase 9.16 baseline (`791`): **`+4`**
  - `+2` tests in `tests/test_phase9_16_1_reconciliation.py`
  - `+2` tests in `tests/test_phase9_17_digital_twin.py`
- Warnings: `42` existing `UserWarning: Singular matrix in solving dual problem` from `sklearn.linear_model._ridge` in `tests/test_real_data_benchmark.py` (pre-existing, unchanged).

## Protected Artifact Integrity (Post-Run SHA-256)

**`9/9` PASSED (`HASH_EXIT=0`)**:

| Artifact | SHA-256 Prefix | Status |
|---|---|---|
| `artifacts/world_model/best_model.pt` | `78ed7a009373` | MATCH |
| `artifacts/world_model/state_scaler.joblib` | `05c489b7c02e` | MATCH |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt` | `77ecac277112` | MATCH |
| `artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib` | `91c97144e87e` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt` | `e86c909aabb3` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt` | `cd83af8f335a` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt` | `4bc157842aae` | MATCH |
| `artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt` | `5ee6bdc4334e` | MATCH |
| `artifacts/incidents/cyberheal.db` | `8ad92e2b9772` | MATCH |

## Browser E2E Verification (`scripts/verify_phase9_17_browser.py`)

- `pages_verified`: **`7/7`** (`udt_overview`, `udt_topology_2d`, `udt_topology_3d`, `udt_snapshots_sim`, `udt_recovery_pred`, `udt_experiments`, `udt_audit`)
- `persisted_snapshots_after_restart`: `1`
- `persisted_simulations_after_restart`: `1`
- `api_failures`: `0`
- `ports_released`: `true`
- Viewports verified: `1920x1080`, `1366x768`, `1024x768`, `390x844`
- Duration: `54066.3 ms`
