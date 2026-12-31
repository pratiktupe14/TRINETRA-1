# Build Reproducibility Guide

```powershell
# 1. Build production React frontend
npm run build

# 2. Run standalone desktop smoke test
$env:PYTHONPATH="src;configs"
.venv\Scripts\python.exe -m shield_rca.v3.desktop.desktop_app --mode test --smoke-test

# 3. Compile PyInstaller onedir bundle (when PyInstaller is installed in a dedicated packaging venv)
pyinstaller --noconfirm --clean packaging/pyinstaller/trinetra_core.spec `
  --distpath D:/TRINETRA/releases/v3/phase9_19_3/dist `
  --workpath D:/TRINETRA/tmp/phase9_19_3/pyi_work

# 4. Compile NSIS installer (when NSIS makensis is installed)
makensis packaging/installer/trinetra_research_preview.nsi
```
