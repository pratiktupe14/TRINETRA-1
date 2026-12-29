# Dataset Scale Validation

> TRINETRA v3.0 — Phase 9.5.1 | Measured `2026-12-29T08:38:08Z` | `SAFE_MODE=True` | `COLLECTION_DISABLED` default

Available RAM: `4.58 GB`. Level 1 (`10k`) and Level 2 (`100k`) streaming executed cleanly:
- `lanl_flows` 100k: `162.15 ms` (`616726.6 rps`)
- `lanl_dns` 100k: `111.4 ms` (`501 windows`)
- `ctu13_scenario1` 100k: `455.25 ms`, labels `{'BOTNET': 0, 'NORMAL': 1133, 'BACKGROUND': 98867}`
- Level 3 (1M): `EXECUTED`.
