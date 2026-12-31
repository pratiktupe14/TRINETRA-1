# DESK01–DESK45 Verification Matrix

| Range | Area | Status | Evidence |
| --- | --- | --- | --- |
| `DESK01–DESK02` | First launch & subsequent launch (`is_first_run`) | **PASS** | `test_desk_first_run_empty_db_caps_and_viewer_bridge` |
| `DESK03` | Single-instance handling | **PASS** | `test_desk_single_instance_lock_and_release` |
| `DESK04–DESK09` | Backend start, timeout, port conflict, crash, restart, graceful stop | **PASS** | `test_desk_managed_backend_lifecycle_port_conflict_timeout_and_crash_restart` |
| `DESK11–DESK12` | Missing dataset (`DATASET_MISSING`), missing model (`MODEL_UNAVAILABLE`) | **PASS** | `test_desk_first_run_empty_db_caps_and_viewer_bridge` |
| `DESK15` | Empty SQLite WAL DB init (zero fake incidents) | **PASS** | `test_desk_first_run_empty_db_caps_and_viewer_bridge` |
| `DESK17–DESK18` | Backup, SHA-256 verify, rollback (migration assistant) | **PASS** | `test_desk_migration_preview_backup_checksum_and_rollback` |
| `DESK19–DESK22` | Unicode (Hindi/Marathi), spaces, alternative root, no D: dependency | **PASS** | `test_desk_portable_paths_modes_unicode_spaces_and_traversal` |
| `DESK26–DESK29` | Navigation, 15 domains, Ctrl+K, Favorites | **PASS** | Phase 9.19.2.2 `2,380/2,380` Playwright + `11/11` shell |
| `DESK30` | Universal Viewer export + redaction + overwrite guard | **PASS** | `test_desk_first_run_empty_db_caps_and_viewer_bridge` |
| `DESK31–DESK37` | Auth, Guardian, fixture recovery, protected artifacts | **PASS** | Full single-pass `819/819` pytest + `9/9` SHA-256 |
| `DESK38` | Log/diagnostic secret redaction | **PASS** | `redact_secret_text()` + `token_exposed_in_diagnostics: false` |
| `DESK39–DESK40` | High-DPI & responsive resizing (7 viewports) | **PASS** | Phase 9.19.2.2 `0/2,380` overflows |
| `DESK41` | Installer `.exe` generation | **BLOCKED_PREREQUISITE** | `PyInstaller` & `makensis` not installed (specs ready) |
| `DESK42–DESK45` | Clean-machine install / upgrade / uninstall / reinstall | **GUEST_UNAVAILABLE** | No clean Windows guest VM available |
