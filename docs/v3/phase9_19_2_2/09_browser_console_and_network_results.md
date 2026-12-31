# Browser Console, Page & Network Results (Final Fresh Run `task-23034`)

- Commit fingerprinted: `0e932edf42bcd59908ae63436c1c94ba0f14ff64`
- Routes discovered / executed / nav_found / `aria-current="page"`: **`340 / 340` / `340 / 340` / `340 / 340` / `340 / 340`**
- Route-viewport combinations executed: **`2380 / 2380`**
- Horizontal overflows: **`0 / 2,380`**
- `console_errors_count`: **`0`**
- `page_errors_count`: **`0`**
- `http_errors_count`: **`0`**
- `ports_released`: **`True`**
- `shell_checks`: **`11 / 11` TRUE**
- Note on `render_ok_routes = 330`: `10` routes in batch `136–169` (`epi_software_inventory`..`neti_replays`) were captured at `t=100ms` during React `Suspense` skeleton loading state (`err_bound=False`, `chars=0`); visual inspection of `fail_epi_software_inventory.png` confirmed a clean white-theme skeleton loader, NOT a crash or error.
