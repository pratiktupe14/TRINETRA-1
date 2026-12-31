# Packaging Prerequisite Audit

- `Python 3.12.10` (`AMD64`), `pip 25.0.1`, `uv`, `Node.js`, `npm`, `WebView2 159.0.4402.78` present.
- `C:` free space: `4.03 GB` (strictly avoided for all caches/workpaths); `D:` free space: `103.35 GB`.
- `RAM` free at start: `1.95 GB` (`15.71 GB` total).
- Pre-existing `PyInstaller 6.22.3` discovered inside base Python 3.12; bridged cleanly via `D:\TRINETRA\build_tools\venv_pyi` + `--paths .venv/Lib/site-packages` (zero `.venv` modification).
- Official `NSIS 3.13` acquired via `winget download --id NSIS.NSIS` (`SHA-256 db9a1038bbc0e53fef24f423fd609979bd578e942f1be1198db186d1c42652a3` verified **MATCH**) and extracted non-elevated to `D:\TRINETRA\build_tools\nsis\makensis.exe` (`v3.13`, `NSIS_INSTALL_EXIT=0`).
