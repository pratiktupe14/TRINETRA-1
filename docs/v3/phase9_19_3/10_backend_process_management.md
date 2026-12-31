# Backend Process Management

- Implemented in `src/shield_rca/v3/desktop/backend_manager.py` (`ManagedBackend`).
- Features: loopback-only (`127.0.0.1`), `find_free_loopback_port()` conflict fallback, `CREATE_NO_WINDOW` (zero console flash), bounded readiness timeout, crash detection, controlled `restart_if_crashed()` (`max_restarts=2`), graceful terminate + PID-tree fallback ONLY for TRINETRA-owned child process, post-stop port-release check.
- Never kills unrelated Python, Node, or browser processes.
