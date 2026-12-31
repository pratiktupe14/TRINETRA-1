# Runtime Control Inventory & Functionality Results

- Discovered across all **340** rendered routes at `1366x768` (see `07_runtime_control_inventory.csv`):
  - `buttons`: **`292`** (`disabled_buttons`: **`18`**)
  - `inputs`: **`163`**
  - `selects`: **`64`**
  - `checkboxes`: **`24`**
  - `tables`: **`238`**
  - `svgs`: **`196`**
  - `links` (`<a href>`): **`0`** (SPA button navigation)
- Static code quality across all 362 `src/` files:
  - `empty_onclick_handlers`: **`0`**
  - `alert_calls`: **`0`**
  - `console_logs` in production routes: **`0`** (`2` only in `LiveLogsExample.jsx`)
- Shell controls functionally verified (**11 / 11 `FUNCTIONAL_PASS`**): `15D↔LEG` toggle, sidebar filter + empty state + Clear filter, Favorites pin/unpin, `Ctrl+K` open + `340 Routes` display + `Escape` close, sidebar collapse/expand, mobile `390x844` drawer open/close.
- Honesty note: Not all 292 page-level buttons were individually clicked end-to-end inside Playwright; page-specific mutations are covered by the isolated API/pytest regression suite (`809 passed` single-pass + `2 passed` isolated) and explicitly labeled separately from shell/navigation control verification.
