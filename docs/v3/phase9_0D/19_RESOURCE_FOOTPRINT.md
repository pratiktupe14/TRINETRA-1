# 19 — Hardware & Resource Footprint (Phase 9.0D)

Pre-implementation snapshot recorded on `develop-v3`:
- System RAM free: `1.62 GB / 15.71 GB` (bounded sample processing chosen specifically to respect low free RAM).
- System drive free (`C:`): `2.46 GB` (all pip caches, temp dirs, isolated pytest dirs, and Parquet writes redirected to `D:`).
- Data drive free (`D:`): `107.35 GB`.
- GPU: RTX 3050 Laptop 6 GB (`5,907 MiB` free; unused in Phase 9.0D because no model training was executed).
- Peak RSS during 7-dataset sample conversion run: `445.21 MB` (max single-job RSS delta `+4.63 MB`).
