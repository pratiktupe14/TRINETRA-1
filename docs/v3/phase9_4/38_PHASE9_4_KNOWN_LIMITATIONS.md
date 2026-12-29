# Phase 9.4 Known Limitations

**Phase:** TRINETRA v3.0 Phase 9.4  
**Generated (UTC):** 2026-12-29T06:24:51Z  
**Safety:** `SAFE_MODE=True` · `HOST_DISABLED` · `DESIGN_ONLY_DISABLED`  

1. Live Windows Event Log adapter reports `BLOCKED / INSUFFICIENT_PERMISSIONS` (`pywin32` not installed; no auto-elevation).
2. Live Linux monitoring unavailable on Windows host (offline LogHub adapter used).
3. Full process command lines intentionally disabled by privacy default.
4. Operational detection validation remains `0.0%` (`INSUFFICIENT_GROUND_TRUTH`).
5. Local live collection stays `COLLECTION_DISABLED` until operator explicitly enables an authorization.
