# Phase 9.19.5 — 20 Upgrade & 21 Rollback Validation (`UP01–UP15`)

Executed live using the **actual Phase 9.19.4 NSIS installer** (`ef69833fac2f...`) upgraded in place to the **actual Phase 9.19.5 NSIS installer** (`e2a067d52174...`) in an isolated path with spaces (`D:\TRINETRA\tmp\p9195_upgrade_inst test`) and disposable user data (`D:\TRINETRA\tmp\p9195_upgrade_userdata`).

| ID | Check | Status | Evidence |
|---|---|---|---|
| `UP01` | Fresh install (9.19.4 baseline) | **PASS** | `rc=0`, `exe_sha=ef69833fac2f` |
| `UP02` | Existing version detection | **PASS** | `HKCU\...\Uninstall`, `ver=3.0.0-research-preview` |
| `UP03` | Upgrade install (9.19.4 → 9.19.5) | **PASS** | `rc=0`, `exe_sha=e2a067d52174` |
| `UP04` | Database preservation | **PASS** | `sha_match=True` |
| `UP05` | Model pack preservation | **PASS** | `ai_pack_marker.json` intact |
| `UP06` | Settings preservation | **PASS** | `user_settings.json` intact |
| `UP07` | Reports preservation | **PASS** | `audit_keep.txt` intact |
| `UP08` | Insufficient disk space refusal | **UNIT_GUARDED** | `DesktopViewerBridge` `<50 MB` guard; NSIS disk check not fault-injected |
| `UP09` | Invalid update package rejection | **PASS_UNIT** | `test_zip_security_rejections` (`CORRUPTED_ARCHIVE`, traversal, `.exe`) |
| `UP10` | Corrupted package rejection | **PASS_UNIT** | `test_zip_security_rejections` (`CORRUPTED_ARCHIVE`) |
| `UP11` | Interrupted update recovery | **DESIGN_ONLY** | `_staging_<ts>` atomic swap implemented for AI packs; power-loss fault injection not executed |
| `UP12` | Rollback to previous release (9.19.4) | **PASS** | `rc=0`, `exe_sha=ef69833fac2f` |
| `UP13` | Uninstall after upgrade (data preserved) | **PASS** | `rc=0`, `exe_gone=True`, `report_kept=True` |
| `UP14` | Reinstall (9.19.5) after uninstall | **PASS** | `rc=0` |
| `UP15` | Startup after upgrade (9.19.5) | **PASS** | `rc=0`, `SMOKE_OK` |

**Result:** **`11/11` live installer upgrade/rollback/uninstall/reinstall checks PASSED** (`5m 29s`). Zero modifications made to operational `cyberheal.db` or user data.
