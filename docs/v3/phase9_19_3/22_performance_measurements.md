# Performance Measurements

- Desktop smoke test (`desktop_app.py --smoke-test`): **`245.2 ms`** (first-run empty WAL DB + static UI server + WebView2 host discovery + clean shutdown).
- `test_phase9_19_3_desktop.py` (6 tests incl. real loopback sidecar crash/restart/timeout): **`45.24s`**.
- Production frontend build (`npm run build`): **`51.70s`**, `index.js` `162.12 kB` (`44.70 kB` gzip), `index.css` `38.59 kB` (`7.17 kB` gzip).
- Full single-pass `pytest -q` (`819` tests): **`676.14s` (`0:11:16`)**.
- Estimated CPU Core footprint (excl. raw datasets & CUDA): **`~1.51 GB`** (`1.44 MB` `dist/`, `102.99 MB` models, `1,385.17 MB` `.venv`).
