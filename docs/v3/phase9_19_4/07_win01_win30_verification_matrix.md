# Phase 9.19.4 — 07 WIN01–WIN30 Verification Matrix

Because no clean Windows guest VM exists on this Home-edition host (`GUEST_UNAVAILABLE`), all guest-specific checks remain honestly marked `BLOCKED_GUEST_UNAVAILABLE`. Checks also verified in an **isolated directory on the development host** are explicitly labeled `DEV_HOST_ISOLATED_ONLY` (never conflated with clean-VM verification).

| ID | Check | Clean Guest Status | Dev-Host Isolated Evidence |
|---|---|---|---|
| WIN01 | Installer launch | `BLOCKED_GUEST_UNAVAILABLE` | Verified silently (`INST_RC=0` in isolated test dir) |
| WIN02 | Standard user installation | `BLOCKED_GUEST_UNAVAILABLE` | Per-user `RequestExecutionLevel user`, zero UAC |
| WIN03 | Default directory install | `BLOCKED_GUEST_UNAVAILABLE` | `$LOCALAPPDATA\Programs\TRINETRA` configured |
| WIN04 | Alternative directory install | `BLOCKED_GUEST_UNAVAILABLE` | Tested via `/D=` isolated directory |
| WIN05 | Install path with spaces | `BLOCKED_GUEST_UNAVAILABLE` | Tested via `isolated_install test` |
| WIN06 | Unicode username/path | `BLOCKED_GUEST_UNAVAILABLE` | Data root `exe_data सुरक्षा test` tested |
| WIN07 | No `D:` drive dependency | `BLOCKED_GUEST_UNAVAILABLE` | Pending clean VM without `D:`; 113 hardcoded dev refs documented |
| WIN08 | No external Python dependency | `BLOCKED_GUEST_UNAVAILABLE` | Stripped `PATH`/env frozen run succeeded |
| WIN09 | No external Node dependency | `BLOCKED_GUEST_UNAVAILABLE` | Embedded Vite `dist/` served by Python loopback |
| WIN10 | No Vite dependency | `BLOCKED_GUEST_UNAVAILABLE` | Static built bundle only |
| WIN11 | Desktop shortcut | `BLOCKED_GUEST_UNAVAILABLE` | Optional NSIS section verified in spec |
| WIN12 | Start menu shortcut | `BLOCKED_GUEST_UNAVAILABLE` | Created in `$SMPROGRAMS\TRINETRA Research Preview` |
| WIN13 | Initial application launch | `BLOCKED_GUEST_UNAVAILABLE` | Executed post-install in Phase 9.19.4 validation |
| WIN14 | Empty database initialization | `BLOCKED_GUEST_UNAVAILABLE` | `trinetra_desktop_state.sqlite` + isolated `cyberheal_desktop.db` |
| WIN15 | Application restart | `BLOCKED_GUEST_UNAVAILABLE` | Executed in Phase 9.19.4 validation |
| WIN16 | Settings persistence | `BLOCKED_GUEST_UNAVAILABLE` | `desktop_setup.json` persists under `data_root\config\` |
| WIN17 | Offline startup | `BLOCKED_GUEST_UNAVAILABLE` | Google Fonts removed; `dist/` has 0 remote CDN links |
| WIN18 | Missing dataset behavior | `BLOCKED_GUEST_UNAVAILABLE` | Reports `UNCONFIGURED`/`DATASET_MISSING` cleanly |
| WIN19 | Missing model behavior | `BLOCKED_GUEST_UNAVAILABLE` | Reports `MODEL_UNAVAILABLE` / `MODEL_PACK_UNAVAILABLE` |
| WIN20 | Application shutdown | `BLOCKED_GUEST_UNAVAILABLE` | Tested in smoke run |
| WIN21 | Backend shutdown | `BLOCKED_GUEST_UNAVAILABLE` | Parent-owned child PID termination verified |
| WIN22 | Port release | `BLOCKED_GUEST_UNAVAILABLE` | Loopback socket release check verified |
| WIN23 | Repeated launch | `BLOCKED_GUEST_UNAVAILABLE` | Tested in cold/warm launch loop |
| WIN24 | Duplicate-instance handling | `BLOCKED_GUEST_UNAVAILABLE` | `SingleInstanceGuard` tested (`tests/`) |
| WIN25 | Application crash recovery | `BLOCKED_GUEST_UNAVAILABLE` | `ManagedBackend.restart_if_crashed` bounded (`max_restarts=2`) |
| WIN26 | Uninstallation | `BLOCKED_GUEST_UNAVAILABLE` | Verified on isolated test install (`UNINST_RC=0`) |
| WIN27 | User database preservation | `BLOCKED_GUEST_UNAVAILABLE` | Verified preserved across uninstall |
| WIN28 | Report preservation | `BLOCKED_GUEST_UNAVAILABLE` | Verified preserved across uninstall |
| WIN29 | Reinstallation | `BLOCKED_GUEST_UNAVAILABLE` | Tested on isolated test install |
| WIN30 | Upgrade compatibility | `BLOCKED_GUEST_UNAVAILABLE` | `HKCU\...\Uninstall` InstallDirRegKey preserved |
