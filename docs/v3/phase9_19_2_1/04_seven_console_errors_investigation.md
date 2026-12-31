# Console & Page Errors Investigation (Zero Suppression)

## A. Phase 9.19.2's 7 Console Errors
- **Root cause (proven by probe `task-22782`):** Playwright's `page.route()` only intercepted `/api/`, letting `http://localhost:8000/health` escape to an unbound port (`net::ERR_CONNECTION_REFUSED`).
- **Fix:** Ran the isolated test backend natively on `127.0.0.1:8000` (with explicit CORS allowlist for the ephemeral `vite preview` origin), enabling real HTTP `/api/`, `/health`, and WebSocket `ws://localhost:8000/api/v1/monitor/ws` with zero proxy deadlocks.

## B. Full 340×7 Pre-Fix Run Errors Discovered & Fixed
- **2 Console errors (`igv_overview`):** `GET /api/v3/application-recovery/reconciliation` blocked by CORS / `net::ERR_FAILED`.
  - **Root cause:** `configs/api/v3_application_recovery_routes.py:135` declared `async def ar_reconciliation(): return reconcile_ar01_ar40()`, running all 40 fixture scenarios synchronously inside the single-threaded asyncio event loop (>30s freeze).
  - **Fix:** Changed to synchronous `def ar_reconciliation()` (AnyIO threadpool) + 120s thread-safe TTL cache. Verified: cold `5706.97 ms` (HTTP 200 + `ACAO` header), warm **`11.43 ms`**.
- **8 Uncaught `pageerror`s (`Request timeout`):** Surfaced while `ar_reconciliation` froze the event loop because 8 pages lacked `catch` blocks around `apiFetch()`:
  - `src/pages/firewall/ConnectionIntelligencePage.jsx`
  - `src/pages/firewall/DefensiveBlockingPage.jsx`
  - `src/pages/firewall/FirewallAuditPage.jsx`
  - `src/pages/firewall/FirewallRulesPage.jsx`
  - `src/pages/firewall/NetworkHealingPage.jsx`
  - `src/pages/malware/MalwareInvestigationPage.jsx`
  - `src/pages/malware/QuarantineCentrePage.jsx`
  - `src/pages/malware/ScanHistoryPage.jsx`
  - **Fix:** Added `error` state, `catch` (ignoring `AbortError`), and `let active = true` unmount cleanup to all 8 pages.

## C. Post-Fix Verification (`task-22946`)
- `ws_opened_count`: **`1`**
- `console_errors_count`: **`0`**
- `page_errors_count`: **`0`**
- `http_errors_count`: **`0`**
- `ports_released`: **`true`**
