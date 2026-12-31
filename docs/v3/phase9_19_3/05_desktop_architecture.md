# Desktop Architecture (Phase 9.19.3)

- **Selected runtime (zero UAC, zero C: bloat):** Microsoft Edge WebView2 (`--app=http://127.0.0.1:<port>/`) + existing production `dist/` served over loopback + managed FastAPI sidecar (`127.0.0.1` ephemeral port) + `src/shield_rca/v3/desktop/`.
- **Alternative scaffold ready:** Tauri 2 config (`packaging/tauri/tauri.conf.json`) with restrictive CSP (`object-src 'none'`, loopback-only `connect-src`) and `currentUser` NSIS mode.
- **No business logic rewritten in Rust; FastAPI & React `dist/` reused directly.**
