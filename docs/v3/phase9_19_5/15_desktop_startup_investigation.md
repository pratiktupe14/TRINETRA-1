# Phase 9.19.5 — 15 Desktop Startup Investigation

## Root Causes Identified & Fixed from Phase 9.19.4 `warm_2` (`RC=1`)
1. **Silent child-process stderr discard:** `backend_manager.py` previously routed child `stderr=subprocess.DEVNULL`, hiding the exact cause of any transient `code 1` backend exit. **Fixed:** stderr now writes to bounded (`2 MB` cap) `TRINETRA_DATA_ROOT/logs/backend_worker.log`, and startup failures report the redacted log tail.
2. **Stale dead-PID lockfile blocking subsequent launches:** `SingleInstanceGuard.acquire()` previously returned `False` forever if a crashed run left `trinetra_desktop.lock` behind. **Fixed:** checks `psutil.pid_exists(old_pid)` (fallback `os.kill(old_pid, 0)`) and cleanly reclaims locks owned strictly by dead PIDs (tested in `test_single_instance_recovers_stale_dead_pid_lockfile`).
3. **`BLK-05` `threat_intel` writes inside `_internal/artifacts/`:** `backend_manager.py` omitted `TRINETRA_IOC_STORE_PATH` and `TRINETRA_ASSET_STORE_PATH`. **Fixed:** both now point strictly to `data_root/config/`; verified `_internal/artifacts` does **NOT** exist after full frozen runtime execution!

No antivirus, Defender, or OS protections were disabled.
