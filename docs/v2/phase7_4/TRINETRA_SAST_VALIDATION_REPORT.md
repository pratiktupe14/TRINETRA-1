# TRINETRA v2.0 — SAST Validation Report (Phase 7.4)

- **Scanner:** `trinetra_builtin_ast_sast` (local-only, zero external uploads)
- **Fixture:** Disposable local synthetic Python/JS repository created under `D:\TRINETRA\tmp\` and removed after evaluation
- **Verified Detections (`6/6` rules):**
  - `PY-UNSAFE-YAML` (`CWE-502`, `HIGH`)
  - `PY-WEAK-HASH` (`CWE-327`, `MEDIUM`)
  - `PY-SHELL-TRUE` (`CWE-78`, `HIGH`)
  - `PY-EVAL-EXEC` (`CWE-95`, `HIGH`)
  - `PY-UNSAFE-PICKLE` (`CWE-502`, `HIGH`)
  - `PY-SQL-CONCAT` (`CWE-89`, `HIGH`)
- **Deduplication:** Re-scanning the identical fixture produced `0` new findings and `6` deduplicated matches.
- **External Scanners:** `bandit`, `semgrep`, `ruff`, `eslint` reported honestly as `UNAVAILABLE` (not installed).
