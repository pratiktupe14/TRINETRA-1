# Defect & Resolution Register

| ID | Severity | Component | Defect | Resolution |
| --- | --- | --- | --- | --- |
| `DEF-01`..`DEF-05` | P1–P2 | Prior phases | Fixed in 9.19.1 / 9.19.2 | Preserved & verified |
| `DEF-06` | P1 | `configs/api/v3_application_recovery_routes.py` | `async def ar_reconciliation()` froze asyncio event loop >30s (caused CORS error + 8 timeouts) | Converted to `def` threadpool + 120s TTL cache (`5706.97 ms` → `11.43 ms`) |
| `DEF-07` | P2 | 8 firewall/malware JSX pages | Missing `catch` block caused uncaught `Request timeout` `pageerror`s | Added `error` state, `catch` (ignoring `AbortError`), unmount guard |
| `DEF-08` | P2 | `src/config/unifiedNavigation.js` | `action_world_model` (6 items) fell into `15 Administration` fallback; stale group IDs | Mapped `action_world_model` → `09 AI Intelligence`; split `self_healing_fw`; `UNMAPPED_FALLBACK=0` |
| `DEF-09` | P3 | `src/components/layout/CommandPalette.jsx` | Stale `18 Modules Locked` footer copy | Updated to `{ALL_NAV_ITEMS.length} Routes · 15 Domains` + route ID search |
| `DEF-10` | P3 | `src/components/charts/Charts.jsx` | Cramped `DonutBreakdown` legend wrapping on 3-column SOC Overview | Stacked legend with `whitespace-nowrap` counts (verified in `rep_01_soc_overview.png`) |
| `DEF-11` | P3 | `src/components/ui/Primitives.jsx` | Missing ARIA `tablist`/`tab`/`aria-selected` on `Tabs`, missing `aria-label` on `ConfirmDialog` | Added WCAG 2.2 AA attributes |
| `DEF-12` | P2 | `tests/test_phase9_5_1_hardening.py` | Hardcoded `63` conversion matrix size after `md`/`yaml` expansion | Updated to `7 * 11 == 77` + `md`=`REPORT_ONLY` |
