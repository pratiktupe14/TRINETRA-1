# Application Lifecycle Validation

- Frozen `TRINETRA.exe --smoke-with-backend` proved real loopback FastAPI startup (`38,537.0 ms` cold), `/health` HTTP 200 (`ok`), static UI `/` HTTP 200, `/__desktop_config.json` HTTP 200, graceful shutdown, and zero recursive GUI launch.
- `ManagedBackend` lifecycle tests (port conflict, readiness timeout, crash detection, controlled restart `<=2`, graceful PID-only cleanup) passed inside `819/819` `pytest -q`.
