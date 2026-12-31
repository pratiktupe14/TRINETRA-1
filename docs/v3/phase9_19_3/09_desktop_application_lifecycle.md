# Desktop Application Lifecycle

1. Validate mode & resolve `PortablePaths` (`development`/`portable`/`installed`/`test`/`research`).
2. Acquire `SingleInstanceGuard` (`Local\TRINETRA_Desktop_v3` Win32 named mutex or lockfile).
3. Create writable per-user subdirectories (never modifies external dataset roots).
4. Execute idempotent `FirstRunSetupManager` (empty SQLite WAL DB, zero synthetic records).
5. Discover runtime capabilities (`MODEL_UNAVAILABLE` if explicit `model_root` missing).
6. Serve production `dist/` on ephemeral loopback port (`127.0.0.1`).
7. Launch `ManagedBackend` sidecar with `CREATE_NO_WINDOW`, ephemeral port, per-launch CSPRNG token.
8. Launch standalone Edge WebView2 (`--app=`, isolated profile under `cache/webview_profile`).
9. On exit: stop static server, terminate TRINETRA-owned backend PID tree, verify port release, release mutex.
