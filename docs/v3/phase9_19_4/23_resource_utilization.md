# Phase 9.19.4 — 23 Resource Utilization

Host hardware: `12th Gen Intel(R) Core(TM) i5-12450HX`, `15.71 GB` RAM, `C:` `4.95 GB` free, `D:` `100.22 GB` free (all build caches, temp dirs, and release artifacts kept strictly on `D:`).

| Operation | Elapsed Time | Disk / Memory Note |
|---|---:|---|
| Preflight free physical RAM | — | `1.90 GB` free / `15.71 GB` total |
| `npm run build` | `39.48 s` | `1,945` modules |
| Clean PyInstaller `--noconfirm --clean` | `529.16 s` | `1,339.15 MB` (`5,377` files), `TRINETRA.exe` `68.22 MB` |
| Portable ZIP (`Optimal`) | `524.81 s` | `460.35 MB` (`482,707,185` B) |
| NSIS `Setup.exe` (`/SOLID lzma`) | `885.92 s` | `238.24 MB` (`249,808,431` B, `25.8%` ratio) |
| Isolated install / uninstall | `195.97 s` / `3.57 s` | `1,339.21 MB` (`5,378` files) |
| `world_model_best_model` CPU inference | `1.10 ms` median | RSS `356.2 → 359.1 → 361.2 MB` (`+5.0 MB`) |
| `START_TRINETRA.bat -CheckOnly` | `65 s` | `LAUNCHER_RC=0` |

Top `_internal` disk consumers: `torch` (`365.14 MB`), `_polars_runtime_32` (`155.88 MB`), `pyarrow` (`84.74 MB`), `scipy` (`51.17 MB`), `numpy.libs` (`20.09 MB`), `scipy.libs` (`19.32 MB`).
No GPU training was executed, no personal applications were closed, and no Windows security settings were modified.
