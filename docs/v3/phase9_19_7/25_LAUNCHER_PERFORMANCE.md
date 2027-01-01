# Phase 9.19.7 — 25 Launcher Performance & Desktop Reliability Summary

- **Measured binary:** `D:\TRINETRA\releases\v3\phase9_19_7\dist\TRINETRA-Core\TRINETRA.exe`
- **SHA-256:** `735ab2867543571ff716d565dc0c1d62b08534aff0d4ad3e1f9b0328c4fed3f9`
- **Orphaned `TRINETRA.exe` after all 40 runs:** `0`

## Desktop Reliability (40 Runs on Fresh Phase 9.19.7 Binary)

| Group | Pass / Total | Min (ms) | Median (ms) | p95 (ms) | Max (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cold_version` | 5/5 | 5233.5 | 5290.3 | 5343.5 | 5343.5 |
| `warm_smoke` | 20/20 | 5610.0 | 5812.1 | 5947.2 | 5951.2 |
| `open_close` | 10/10 | 5748.8 | 6227.8 | 8146.2 | 8146.2 |
| `backend_restart` | 5/5 | 16398.2 | 17363.6 | 19705.3 | 19705.3 |

## Launcher `START_TRINETRA.bat -CheckOnly` (20 Runs, Includes `DEF-9196-01`)

| Group | Pass / Total | Min (ms) | Median (ms) | p95 (ms) | Max (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `cold_5` | 5/5 | 2874.8 | 3159.9 | 3728.6 | 3728.6 |
| `warm_10` | 10/10 | 2190.3 | 2370.2 | 3331.0 | 3331.0 |
| `constrained_5` | 5/5 | 2159.5 | 2171.1 | 2271.6 | 2271.6 |
