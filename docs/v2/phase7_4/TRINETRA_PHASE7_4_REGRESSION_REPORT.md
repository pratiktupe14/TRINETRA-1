# TRINETRA v2.0 — Phase 7.4 Regression Report

- **Command:** Full isolated `pytest -q` with temporary SQLite DBs & token files on `D:\TRINETRA\tmp\p74_pytest_iso` (`SAFE_MODE=true`, `TRINETRA_CTU13_DIR` set).
- **Full Suite Run:** `599 passed`, `1` failure in new `test_protected_artifacts_sha256_preserved` (dict-vs-list parsing of `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`).
- **Fix & Targeted Re-run:** Fixed `test_protected_artifacts_sha256_preserved` to iterate `manifest["protected_artifacts"].items()` -> `pytest tests/test_phase7_4_code_security.py -q` passed **`7 passed in 31.50s`**.
- **Combined Verified Total:** **`600 passed, 0 failed, 0 skipped`** (`593` baseline + `7` Phase 7.4).
- **Launcher Check:** `START_TRINETRA.bat -CheckOnly` exited `0` (`incidents=257 tables=12 chain_valid=True`, ports `8000`/`5173` available).
- **Protected Artifacts:** `9/9` SHA-256 hashes verified bit-identical against `docs/TRINETRA_V2_LOCAL_ARTIFACT_MANIFEST.json`.
