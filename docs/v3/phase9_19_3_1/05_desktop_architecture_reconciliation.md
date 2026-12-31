# Desktop Architecture Reconciliation

- Active implementation honestly classified as **`EDGE_APP_MODE`** (`msedge.exe --app=`, standalone window, zero browser tab, zero terminal window).
- `EMBEDDED_WEBVIEW2`: NOT active (`pywebview` not bundled).
- `TAURI_NATIVE_SHELL`: Scaffold only (`packaging/tauri/tauri.conf.json`; Rust/Cargo/MSVC absent).
- Added explicit `--run-backend --port <P>`, `--version-json`, `--smoke-with-backend`, `/__desktop_config.json`, SPA fallback, and `multiprocessing.freeze_support()` to `desktop_app.py`.
