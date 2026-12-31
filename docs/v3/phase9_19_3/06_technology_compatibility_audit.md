# Technology Compatibility Audit (Live Host Probe)

| Tool / Runtime | Status | Version / Note |
| --- | --- | --- |
| Microsoft Edge WebView2 | **AVAILABLE** | `159.0.4402.78` (`msedge.exe` present) |
| Node.js / npm | **AVAILABLE** | `node`, `npm` on PATH |
| Python | **AVAILABLE** | `3.12.10` (`.venv`) |
| Pillow / tkinter | **AVAILABLE** | `Pillow 13.0.0`, stdlib `tkinter` |
| DuckDB / Polars / PyArrow / OpenPyXL / ReportLab / PyYAML / pySigma / yara-python / torch-cpu / sklearn | **AVAILABLE** | All present in `.venv` |
| Rust / Cargo / MSVC `cl` / `vswhere` | **MISSING** | Not installed; ~6–10 GB on C: + UAC required |
| PyInstaller | **MISSING** | Not installed in `.venv` (spec ready) |
| NSIS (`makensis`) / Inno Setup (`iscc`) | **MISSING** | Not installed (`.nsi` script ready) |
| `pywebview` / `pystray` | **MISSING** | Not installed; Edge `--app=` WebView2 used instead |
