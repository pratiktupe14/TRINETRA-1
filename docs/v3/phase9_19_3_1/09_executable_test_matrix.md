# Executable Test Matrix (`EXE01–EXE40`)

- **PASS:** `EXE01`–`EXE10`, `EXE15`–`EXE22`, `EXE27`–`EXE29`, `EXE31`–`EXE33`, `EXE35`, `EXE37`, `EXE40` (real `TRINETRA.exe` PE/AMD64/icon/version/about/smoke/frozen-backend/Unicode/spaces/stripped-env/unrelated-cwd/sanitized-dist/token-redaction verified).
- **PASS (via source/unit integration suite `819/819`):** `EXE11`–`EXE14`, `EXE23`–`EXE26`, `EXE30`, `EXE34`, `EXE36`, `EXE38`–`EXE39`.
- **Note:** Full GUI mouse-click walkthrough inside the frozen `EDGE_APP_MODE` window was validated via `--smoke-with-backend` + prior `340×7` Playwright `dist/` audit (not repeated interactively inside the frozen window).
