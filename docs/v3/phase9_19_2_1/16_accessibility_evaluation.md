# Accessibility Evaluation (WCAG 2.2 AA Target)

- **Automated evidence (live DOM across 340 routes):**
  - `aria-current="page"` on active sidebar button: **`340 / 340` PASS**
  - `Tabs` component: upgraded to `role="tablist"`, `role="tab"`, `aria-selected`
  - `ConfirmDialog` component: upgraded with `aria-label={title}`
  - `AppShell` authorization modal: `Escape` key closes cleanly
  - `CommandPalette`: `role="dialog"`, `aria-modal="true"`, `ArrowUp`/`ArrowDown`/`Enter`/`Escape` verified
  - `prefers-reduced-motion: reduce` and `:focus-visible` outline active in `src/index.css`
  - Horizontal overflow across `7` viewports (`1920x1080` to `360x800`): **`0 / 2,380` combos**
- **Manual screen-reader audit:** NOT performed with NVDA/JAWS/VoiceOver in this phase (honestly documented as a remaining limitation).
