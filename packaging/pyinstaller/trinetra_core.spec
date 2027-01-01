# -*- mode: python ; coding: utf-8 -*-
"""TRINETRA v3.0 Core — Reproducible PyInstaller onedir Spec (Phase 9.19.3.1).

Builds a real standalone Windows x64 `TRINETRA-Core/TRINETRA.exe` with:
- Embedded production React/Vite `dist/` frontend
- Frozen `--run-backend --port <P>` Uvicorn/FastAPI sidecar (no external Python needed)
- Branded multi-size Windows icon (`trinetra_icon.ico`)
- `licenses/THIRD_PARTY_NOTICES.md` + `licenses/sbom_cyclonedx.json` + `version.json`
- Explicitly excludes `scapy` (GPL-2.0-only), `psycopg*` (LGPL-3.0-only), `pytest`,
  `playwright`, `IPython`, `jupyter`, raw datasets, CUDA SDKs, and `cyberheal.db`.
"""

import json
import time
from pathlib import Path

block_cipher = None
REPO_ROOT = Path(SPECPATH).resolve().parents[1]
VENV_SITE = REPO_ROOT / ".venv" / "Lib" / "site-packages"

# Write fresh build version metadata outside repo inside workpath
ver_file = Path(workpath) / "version.json"
ver_file.parent.mkdir(parents=True, exist_ok=True)
ver_file.write_text(json.dumps({
    "name": "TRINETRA",
    "version": "3.0.0-research-preview",
    "edition": "Research Preview (UNSIGNED_RESEARCH_PREVIEW)",
    "desktop_architecture": "EDGE_APP_MODE",
    "built_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "safe_mode": True,
    "host_remediation": "HOST_DISABLED",
}, indent=2), encoding="utf-8")

# Bundle only clean configuration files (NEVER configs/artifacts/, *.db, *.sqlite*, .env, or tokens!)
_config_datas = []
for _cp in (REPO_ROOT / "configs").rglob("*"):
    if not _cp.is_file():
        continue
    if "artifacts" in _cp.parts or "__pycache__" in _cp.parts:
        continue
    if _cp.suffix.lower() in {".db", ".sqlite", ".sqlite3", ".env", ".pt", ".pth", ".joblib"}:
        continue
    if "operator_token" in _cp.name.lower():
        continue
    _rel_dir = str(_cp.parent.relative_to(REPO_ROOT))
    _config_datas.append((str(_cp), _rel_dir))

datas = [
    (str(REPO_ROOT / "dist"), "dist"),
    *_config_datas,
    (str(REPO_ROOT / "packaging" / "assets" / "trinetra_icon.ico"), "assets"),
    (str(REPO_ROOT / "packaging" / "licenses" / "THIRD_PARTY_NOTICES.md"), "licenses"),
    (str(REPO_ROOT / "packaging" / "licenses" / "sbom_cyclonedx.json"), "licenses"),
    (str(ver_file), "."),
]

hiddenimports = [
    "uvicorn",
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "api.main",
    "starlette",
    "fastapi",
    "pydantic",
    "shield_rca",
    "shield_rca.v3.core.portable_paths",
    "shield_rca.v3.desktop.desktop_app",
    "shield_rca.v3.desktop.backend_manager",
    "shield_rca.v3.desktop.first_run",
    "shield_rca.v3.desktop.single_instance",
    "shield_rca.v3.desktop.universal_viewer_bridge",
    "shield_rca.v3.desktop.offline_ai_pack",
    "shield_rca.v3.desktop.offline_inference_runtime",
    "shield_rca.v3.predictive_world_model.neural_world_models",
    "shield_rca.v3.anomaly_intelligence.neural_models",
    "shield_rca.v3.network_intelligence.universal_viewer",
    "reportlab.graphics",
    "openpyxl",
    "yaml",
    "sqlite3",
]

excludes = [
    "pytest",
    "playwright",
    "matplotlib.tests",
    "scapy",          # GPL-2.0-only: excluded from Core
    "psycopg",        # LGPL-3.0-only: excluded from Core
    "psycopg_binary",
    "psycopg2",
    "psycopg2_binary",
    "IPython",
    "jupyter",
    "torch.test",
    "torch.utils.tensorboard",
    "tkinter.test",
]

pathex = [
    str(REPO_ROOT / "src"),
    str(REPO_ROOT / "configs"),
    str(VENV_SITE),
]

a = Analysis(
    [str(REPO_ROOT / "src" / "shield_rca" / "v3" / "desktop" / "desktop_app.py")],
    pathex=pathex,
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TRINETRA",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,  # Zero unnecessary terminal window
    icon=str(REPO_ROOT / "packaging" / "assets" / "trinetra_icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="TRINETRA-Core",
)
