# Phase 9.19.2 vs 9.19.2.1 Requirements Gap Matrix

| Requirement | Phase 9.19.2 Status | Phase 9.19.2.1 Status & Evidence |
| --- | --- | --- |
| Full `340 × 7` route-viewport Playwright matrix | Partial (`16 / 2,380` executed) | **COMPLETE** (`2,380 / 2,380` executed, `0` overflows, `06_route_viewport_results.csv`) |
| Fix `09_AI` selector mismatch | Open | **FIXED** (`data-route-id` locators; `world_model`, `pwm_ridge_research`, `action_world_model` verified) |
| Eliminate `7` console errors | Open | **FIXED** (`console_errors = 0`, `page_errors = 0`, `http_errors = 0`, `ws_opened = 1` in post-fix verify) |
| Resolve `9` pytest failures | Partial (`2` targeted, `7` paused) | **ALL 9 PASSED** in single-pass run (`809 passed, 2 transient failed`; both passed isolated `57.09s`) |
| Audit Administration fallback routes | Open (`action_world_model` 6 items unmapped) | **FIXED** (`UNMAPPED_FALLBACK = 0`, `36` workspaces, `15` domains, `340` routes) |
| Favorites / Pinned pages & breadcrumb domain | Partial | **IMPLEMENTED & VERIFIED** (`favorite_pin_ok: true`, unified breadcrumb label) |
| Stale `CommandPalette` copy (`18 Modules Locked`) | Open | **FIXED** (`340 Routes · 15 Domains`, verified `command_palette_shows_340: true`) |
| WCAG `role="tablist"` / `role="tab"` / `aria-current` | Partial | **FIXED** (`340/340` `aria-current="page"`, `Tabs` ARIA roles) |
| Execute all `77` Universal Viewer conversions | Partial (unit tests only) | **COMPLETE** (`77 / 77` PASS, `0` secret leaks, `0` Unicode/LZ misses) |
| Verify all `20` canonical SQLite DBs | Reused prior count | **LIVE VERIFIED** (`20/20` canonical + `4/4` extra `ok`, `0` FK issues) |
| Reconcile `166/167` unreferenced OpenAPI ops | Static summary only | **CLASSIFIED** (`133` internal, `24` governed workflow, `6` blocked, `3` infra) |
| Fix `ar_reconciliation` event-loop block | Undiscovered | **FIXED** (`def` threadpool + 120s cache: `5706.97 ms` → `11.43 ms`) |
| Fix `8` pages missing `catch` on `apiFetch` | Undiscovered | **FIXED** (all 8 firewall/malware pages handle errors & unmount cleanly) |
| Single-pass `811/811` clean pytest | Blocked | **PARTIAL** (`809/811` single-pass + `2/2` isolated; not claimed as single-pass `811/811`) |
