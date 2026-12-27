# TRINETRA v2.0 — Installation & Portability Validation (Phase 8.1)

- **Python Runtime:** `3.12.10` (`.venv/`), core deps verified by `START_TRINETRA.bat -CheckOnly`.
- **Node.js Runtime:** `v24.15.0` (`package.json`, `package-lock.json`), builds `1,676` modules cleanly via `npm run build`.
- **Excluded Local Assets Required for Optional Features:** Model checkpoints (`*.pt`, `*.joblib`), raw datasets (`CIC-IDS2017`, `CSE-CIC-IDS2018`, `CTU-13`), operational SQLite DBs, `.trinetra_operator_token`, optional `D:\TRINETRA\.venv_cuda`, and optional `Npcap 1.90`.
- **Graceful Degradation:** Missing optional external providers (`bandit`, `semgrep`, `gitleaks`, `defender_for_endpoint`, `enterprise_nac_provider`, `immutable_cloud_lock`) report `UNAVAILABLE` / `LICENSE_REQUIRED` / `UNCONFIGURED` honestly.
