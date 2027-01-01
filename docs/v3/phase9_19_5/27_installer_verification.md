# Phase 9.19.5 — 27 Installer Verification

- **Baseline installer (9.19.4):** `TRINETRA-3.0.0-research-preview-x64-Setup.exe` (`8e336f90504b5c37cc3716c49266b0f74a7301cd37ccf7b06fed91cce0ac980b`) — **preserved intact**.
- **Phase 9.19.5 installer:** `TRINETRA-3.0.0-research-preview-x64-Setup.exe` (`249,811,093` B / `238.24 MB`, SHA-256 `136fd7b4378da1799fb280b30dbed825bfbf7d691b32b7465c5024ee3a308ab8`, `NSIS_RC=0`, `858.51 s`, `25.8%` compression ratio).
- **Verified live lifecycle:** Fresh 9.19.4 install (`UP01`) → HKCU detection (`UP02`) → upgrade to 9.19.5 (`UP03`) → DB/pack/settings/report preservation (`UP04`–`UP07`) → post-upgrade smoke (`UP15`) → rollback to 9.19.4 (`UP12`) → uninstall (`UP13`) → reinstall 9.19.5 (`UP14`).
- **Signing status:** `UNSIGNED_RESEARCH_PREVIEW` (`SIGNING_PENDING = true`).
