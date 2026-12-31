# Resource Utilization Report

- RAM: `15.71 GB` total; `0.41 GB` free at start (user Chrome `~3.7 GB`, Defender `1.18 GB` — untouched), `1.25–2.16 GB` during Playwright `340×7`, `2.63 GB` pre-pytest / `3.05 GB` post-pytest.
- Disk: `C:` `8.08 GB` free, `D:` `103.46 GB` free (all caches/checkpoints on `D:`).
- Battery: `100%`, AC plugged (`BatteryStatus=2`).
- Playwright cold API startup: `85789.7 ms`; route transition p50 `383.9 ms` / p95 `450.8 ms`.
