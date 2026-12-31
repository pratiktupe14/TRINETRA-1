# Application Resource Consumption

- Cold frozen backend startup: `38,537.0 ms` (`--smoke-with-backend`).
- Installed smoke launch (no backend): `34.7 ms`.
- NSIS compilation CPU/RAM: `makensis` `107.7 MB` RAM, `828.16s` wall time.
- Full single-pass `pytest -q` (`819` tests): `PRE_PYTEST_AVAIL_GB=1.950`, `POST_PYTEST_AVAIL_GB=2.871`, duration `298.70s`.
