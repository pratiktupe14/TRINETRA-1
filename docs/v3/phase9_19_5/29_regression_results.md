# Phase 9.19.5 — 29 Regression Results

Every command exit code is reported verbatim below. Separate reruns are **NOT** aggregated into a false single-pass result.

| Command / Gate | Exit Code | Elapsed | Measured Result |
|---|---:|---:|---|
| `pytest tests/test_phase9_19_4_validation.py tests/test_phase9_19_5_offline_ai.py -q` | `0` | `11.91 s` | `12 passed` |
| `npm run build` | `0` | `12.95 s` | `1,945` modules built cleanly |
| Clean PyInstaller (`--noconfirm --clean`) | `0` | `535.48 s` | `TRINETRA.exe` `68.26 MB`, `5,377` files, `0` leaks |
| Portable ZIP (`Optimal`) | `0` | `161.83 s` | `460.38 MB` (`482,741,426` B) |
| NSIS `Setup.exe` (`v3.13`, `/SOLID lzma`) | `0` | `858.51 s` | `238.24 MB` (`249,811,093` B) |
| AI Pack ZIP build + 10/10 runtime inference | `0` | `17 s` | `2.71 MB` (`2,838,596` B), `10/10` OK |
| Frozen `TRINETRA.exe` AI Pack install + 10/10 inference | `0` | `41 s` | `10/10` OK, `401` auth, `400` zero-pad, `BLK-05` closed |
| Live `UP01–UP15` upgrade / rollback / uninstall suite | `0` | `329 s` | `11/11` live installer checks PASS |
| 40-run startup & restart reliability suite | `0` | `541 s` | `40/40` PASS (`0` failures, `0` orphans) |
| **Full single-pass `pytest -q`** | **`1`** | **`617.30 s`** | **`830 passed, 1 failed`** (`test_gate_windows_launcher_checkonly_passes` timed out at `90s`) |
| Standalone rerun: `test_gate_windows_launcher_checkonly_passes` | `0` | `82.50 s` | `1 passed` (`RERUN_TEST_RC=0`, note `7.5s` headroom under `90s` limit) |
| Standalone `START_TRINETRA.bat -CheckOnly` | `0` | `51 s` | `LAUNCHER_RC=0` (`DB_OK version=2 incidents=257 tables=12 chain_valid=True`) |
| Post-run protected artifacts | `0` | — | **`9/9` MATCH** |
| Post-run Phase 9.19.4 release integrity | `0` | — | **`5/5` MATCH** |
