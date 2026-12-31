# Universal Viewer Desktop Integration

- Implemented in `src/shield_rca/v3/desktop/universal_viewer_bridge.py` (`DesktopViewerBridge`).
- Enforces: allowlisted `exports` directory, `resolve_safe()` traversal rejection, overwrite confirmation (`FileExistsError` unless `overwrite_confirmed=True`), low-disk refusal (`< 50 MB` free), secret redaction, formula neutralization, Unicode preservation, and SHA-256 integrity.
- Tested end-to-end with Hindi/Marathi Unicode + `password=LeakCheck99` secret redaction + overwrite refusal in `test_phase9_19_3_desktop.py`.
- All `11` formats / `77` conversion cells preserved from Phase 9.19.2.1 (`77/77` PASS).
