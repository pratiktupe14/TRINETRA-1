# Filesystem Portability Audit

- Full scan (`src/`, `configs/`, `scripts/`): **`136` files, `363` occurrences**.
- Classification breakdown: `{"RUNTIME_REQUIRED": 32, "EXTERNAL_DATASET": 48, "RESEARCH_ONLY": 266, "DEVELOPMENT_ONLY": 15, "DOCUMENTATION": 2}`.
- Portable abstraction built at `src/shield_rca/v3/core/portable_paths.py` supporting `development`, `portable`, `installed` (`%LOCALAPPDATA%\TRINETRA\`), `test`, and `research` modes with all 11 subdirectories (`config`, `databases`, `models`, `datasets`, `processed`, `logs`, `reports`, `exports`, `backups`, `cache`, `temp`).
- Optional migration assistant supports read-only preview, explicit confirmation (`confirmed=True`), pre-backup, SHA-256 verification, source preservation, and rollback.
