# Browser Coverage Matrix (Honest)

- Theoretical full matrix: `340 × 7 = 2,380` route-viewport combos.
- Actually executed in Phase 9.19.2 Playwright run: **`16` combos** (`9/10` representative domain routes + `7` viewports on `soc_overview`).
- Earlier routes not re-executed in this battery-mode run are honestly recorded as `NOT_RUN` in 9.19.2 (statically verified 340/340).
