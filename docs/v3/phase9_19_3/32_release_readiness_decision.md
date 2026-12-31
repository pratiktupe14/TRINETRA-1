# Release Readiness Decision & Classifications

| Classification | Status | Basis |
| --- | --- | --- |
| `DESKTOP_SHELL_READY` | **YES** | Edge WebView2 `--app=` desktop runtime + `SMOKE_OK` (`245.2 ms`) + `6/6` tests + icon + Tauri/NSIS/PyInstaller specs |
| `PORTABILITY_VERIFIED` | **YES** | `portable_paths.py` (5 modes, 11 subdirs, Unicode/spaces/no-D:, migration+rollback) + 7 core configs remediated |
| `PACKAGED_BACKEND_READY` | **NO** | PyInstaller spec ready, not compiled (`PyInstaller` absent) |
| `INSTALLER_GENERATED` | **NO** | NSIS script ready, not compiled (`makensis` absent) |
| `INSTALLATION_VERIFIED` | **NO** | Installer not generated |
| `CLEAN_MACHINE_VERIFIED` | **NO** | `GUEST_UNAVAILABLE` |
| `UPGRADE_VERIFIED` | **NO** | Pending installer build & clean VM |
| `UNINSTALL_VERIFIED` | **NO** | Pending installer build & clean VM |
| `LICENSE_REVIEW_PENDING` | **YES** | `scapy` (GPL-2.0-only), `psycopg` (LGPL-3.0-only), `pySigma` (LGPL-2.1-only), `certifi`/`orjson` (MPL-2.0) |
| `SIGNING_PENDING` | **YES** | `UNSIGNED_RESEARCH_PREVIEW` |
| `FULL_REGRESSION_PASS` | **YES** | **`819 passed, 0 failed, 0 skipped, 0 warnings`** single-pass (`676.14s`, `PYTEST_EXIT=0`) |
| `PARTIAL_VALIDATION` | **YES** | Clean VM, compiled `.exe`/`.msi`, and manual screen-reader audit remain pending |
| `RESEARCH_ONLY` | **YES (ACTIVE)** | Mandatory safety posture (`SAFE_MODE=True`, `HOST_DISABLED`, `PRODUCTION_PROMOTION_ENABLED=False`) |
| `RELEASE_CANDIDATE_ELIGIBLE` | **NO** | Deferred pending compiled/signed installer, clean VM test, and license clearance |
