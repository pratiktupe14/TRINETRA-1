# TRINETRA v2.0 — Protected Artifact Write Guard (Phase 7.5.1)

- **Module:** `src/shield_rca/v2/protected_guard.py`
- **Protected Paths (`10`):**
  - `8` ML model/scaler checkpoints (`best_model.pt`, scaler, Candidate C checkpoint & scaler, D1–D4)
  - `artifacts/incidents/cyberheal.db`
  - `artifacts/runtime_logs/.trinetra_operator_token`
- **Normalization:** Uses `os.path.normcase(str(Path(candidate).resolve()))` to catch relative traversal (`..`), symlinks, and Windows case-insensitivity.
- **Enforcement:** `assert_not_protected_test_target()` raises `PermissionError` before any test write can proceed.
