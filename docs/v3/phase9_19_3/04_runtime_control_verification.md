# Runtime Control Verification Summary

- Shell controls verified (`11/11` PASS across Phase 9.19.2.1/2.2): `15D↔LEG`, sidebar search/empty/clear, Favorites pin/unpin, `Ctrl+K` palette (`340 Routes`), Escape, collapse/expand, mobile `390x844` drawer.
- `292` page-level buttons inventoried in `docs/v3/phase9_19_2_2/05_runtime_interactive_control_inventory.csv`; desktop shell adds `About JSON`, `--smoke-test`, and scoped `DesktopViewerBridge` save/overwrite-guard controls (all tested in `test_phase9_19_3_desktop.py`).
