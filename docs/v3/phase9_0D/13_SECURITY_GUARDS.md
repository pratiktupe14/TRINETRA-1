# 13 — Security Controls & Untrusted-Input Guards

`src/shield_rca/v3/data_engineering/security.py` protects against malicious or malformed dataset inputs:
- **Archive Traversal Refusal:** Rejects `..`, absolute POSIX paths, and Windows drive-letter paths in member names.
- **Executable Blocking:** Refuses `.exe`, `.dll`, `.sys`, `.bat`, `.cmd`, `.ps1`, `.vbs`, `.msi`, `.scr`, `.com`, `.sh`, `.elf`, `.so`.
- **Symlink / Junction Refusal:** Rejects reparse points via `is_reparse_or_symlink()`.
- **Incomplete Download Blocking:** Refuses `.crdownload`, `.part`, `.tmp`.
- **HTML Disguise Detection:** Inspects first 256 bytes and rejects `<!doctype html` / `<html` disguised as CSV/log files.
- **Protected Artifact Guard:** Refuses writes targeting operational `cyberheal.db`, model checkpoints, scalers, or anything outside `12_processed/` with `.parquet` extension.
- **No Code Execution:** `code_owasp_py` and `code_juliet` are marked `NO_EXECUTION`; `/api/v3/data-engineering/jobs/start` refuses them with `HTTP 400`.
