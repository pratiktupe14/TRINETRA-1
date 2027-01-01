# Phase 9.19.6 — 46 Reproducibility Guide & 47 UAT Checklist & 49 Phase 9.20 Prerequisites

## Reproducibility (`46`)
1. `git checkout develop-v3`
2. Run `.venv\Scripts\python.exe -m pytest -q`
3. Run `START_TRINETRA.bat -CheckOnly` (`~3.9s` cold median)
4. Run `npm run build`
5. Rebuild PyInstaller via `packaging/pyinstaller/trinetra_core.spec` + NSIS `packaging/installer/trinetra_research_preview.nsi` (keep `TEMP`/`TMP` on `D:`).

## Phase 9.20 Prerequisites (`49`)
1. Rebuild `TRINETRA-Core`, `Setup.exe`, and `Portable.zip` incorporating `DEF-9196-02` & `DEF-9196-03`.
2. Execute `WIN01–WIN30` on a real clean Windows 11 standard-user VM.
3. Obtain Authenticode code-signing certificate & complete legal license review (`pySigma`, `certifi`, `orjson`, model weights).
4. Execute 60-minute endurance run & eliminate remaining `113` `D:\TRINETRA` dev fallback literals.
