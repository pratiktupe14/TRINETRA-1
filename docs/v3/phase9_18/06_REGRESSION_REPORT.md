# Regression Report — Phase 9.17.1 + Phase 9.18

## Single-Pass Full Regression Suite

- Command: `pytest -q` (isolated venv `D:\TRINETRA\TRINETRA-main\.venv\Scripts\python.exe`, `TRINETRA_SAFE_MODE=true`)
- Result: **`799 passed, 0 failed, 0 skipped, 2 warnings`** in `321.81s (0:05:21)`
- Delta from Phase 9.17 baseline (`795`): **`+4`** (`tests/test_phase9_17_1_and_9_18.py`)
- Warnings delta: **`42 -> 2`** (**all 42 `sklearn.linear_model._ridge` singular-matrix warnings eliminated** via `float64` + `solver="svd"` in `src/shield_rca/world_model/baselines.py`, with zero global warning suppression). The 2 remaining warnings are `DeprecationWarning: Accessing jsonschema.__version__ is deprecated` (optional cleanup: use `importlib.metadata.version("jsonschema")` in a follow-up).

## Protected Artifact Integrity (Post-Run SHA-256)

**`9/9` MATCH (`HASH_EXIT=0`)**:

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
