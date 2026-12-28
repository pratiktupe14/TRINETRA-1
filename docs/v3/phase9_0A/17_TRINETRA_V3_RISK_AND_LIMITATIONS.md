# TRINETRA v3.0 — Risks & Limitations

1. **System Drive & RAM Headroom:** System drive free space (`8.75 GB < 15 GB`) blocks safe GPU neural training; low free RAM (`2.82 GB`) prevented a fresh live Chromium Playwright sweep.
2. **Firmware Virtualization Disabled:** `VirtFirmware=False` blocks guest VM isolation & OS repair lab testing (Phase 9.19).
3. **Missing / Unconfirmed Rule Sets:** `SigmaHQ` missing; `Elastic Protection Artifacts` still carries `.crdownload` extension despite valid CRC.
4. **No Public Causal Intervention Data:** `08_defensive_intervention` and `09_recovery_outcome` remain `PLANNED_NOT_GENERATED`.
5. **Same-Drive Backup Only:** Local backup is **not** off-device disaster recovery protection.
6. **External Security Tooling Missing:** `bandit`, `semgrep`, `gitleaks`, `pip-audit`, `ruff`, `eslint` unavailable locally.
7. **Safety Lock:** Physical-host remediation and Level 4 autonomy remain strictly disabled (`SAFE_MODE=True`).
