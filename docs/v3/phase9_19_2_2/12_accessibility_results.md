# Accessibility Results (WCAG 2.2 AA Target)

- **Automated / DOM verified:**
  - `aria-current="page"`: **`340 / 340` PASS**
  - `Tabs`: `role="tablist"`, `role="tab"`, `aria-selected`
  - `ConfirmDialog`: `aria-label={title}`
  - `AppShell` auth modal & `CommandPalette`: `role="dialog"`, `aria-modal="true"`, `Escape` close
  - `:focus-visible` outline & `prefers-reduced-motion: reduce` in `src/index.css`
  - Responsive zero overflow across `7` viewports (`1920x1080` down to `360x800`): **`0 / 2,380`**
- **Manual screen-reader status:** **`MANUAL_SCREEN_READER_PENDING`**
- Manual checklist: NVDA/VoiceOver landmark sweep (`banner`, `navigation`, `main`), table header announcements, `Ctrl+K` live-region announcements, chart text alternative review, 200% browser zoom reflow check.
