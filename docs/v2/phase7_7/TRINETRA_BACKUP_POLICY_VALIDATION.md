# TRINETRA v2.0 — Backup Policy Validation (Phase 7.7)

- Explicit `owner_authorized=True` required; root drives and protected TRINETRA artifacts rejected.
- `auto_delete_enabled` locked `False`.
- Excludes `.git`, `.venv`, `.venv_cuda`, `node_modules`, `__pycache__`, `.pytest_cache`, `runtime_logs`, `.pt`, `.pth`, `.joblib`, `.db`, `.env`, `.pem`, `.key`, and symlinks.
