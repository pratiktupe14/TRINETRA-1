# 11 — Resource Governance Report

`ResourceGovernor` (`resource_governor.py`) evaluates live `psutil` RAM/CPU + `shutil.disk_usage` (`C:`/`D:`) + temp/output estimate + `max_workers=1`.
- **Default Production Thresholds:** `min_avail_ram_gb=0.75`, `min_c_free_gb=1.0`, `min_d_free_gb=5.0`, `max_cpu_pct=95.0`, `max_workers=1`.
- **Experiment K (Injected Low RAM / Low C: Disk):** Snapshot `(avail_ram=0.30GB, c_free=0.50GB)` blocked job admission as **`RESOURCE_BLOCKED`** with reason `LOW_RAM: 0.30GB < 1.00GB; LOW_C_STORAGE: 0.50GB < 2.00GB`.
- Production thresholds remain intact and unmodified.
