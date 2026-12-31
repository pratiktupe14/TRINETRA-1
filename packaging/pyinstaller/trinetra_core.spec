# -*- mode: python ; coding: utf-8 -*-
"""TRINETRA v3.0 Core — Reproducible PyInstaller onedir Spec (Phase 9.19.3).

Usage (inside a dedicated packaging venv with PyInstaller installed):
    pyinstaller --noconfirm --clean packaging/pyinstaller/trinetra_core.spec ^
        --distpath D:/TRINETRA/releases/v3/phase9_19_3/dist ^
        --workpath D:/TRINETRA/tmp/phase9_19_3/pyi_work

Design choices:
- `onedir` (preferred over `onefile`) eliminates slow startup temp extraction and lowers %TEMP% bloat.
- Excludes raw datasets, operational `cyberheal.db`, CUDA SDKs, tests, dev tools, and GPL `scapy`
  (optional live capture) / LGPL `psycopg` (optional PostgreSQL) from default Core distribution.
"""

from pathlib import Path

block_cipher = None
REPO_ROOT = Path(SPECPATH).resolve().parents[1]

datas = [
    (str(REPO_ROOT / "dist"), "dist"),
    (str(REPO_ROOT / "configs"), "configs"),
    (str(REPO_ROOT / "packaging" / "assets" / "trinetra_icon.ico"), "assets"),
    (str(REPO_ROOT / "packaging" / "licenses" / "THIRD_PARTY_NOTICES.md"), "licenses"),
]

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
    "api.main",
    "shield_rca.v3.core.portable_paths",
    "shield_rca.v3.desktop.desktop_app",
    "shield_rca.v3.desktop.backend_manager",
    "shield_rca.v3.desktop.first_run",
    "shield_rca.v3.desktop.single_instance",
    "shield_rca.v3.network_intelligence.universal_viewer",
    "reportlab.graphics",
    "openpyxl",
    "yaml",
    "duckdb",
    "pyarrow.parquet",
]

excludes = [
    "pytest",
    "playwright",
    "matplotlib.tests",
    "scapy",          # GPL-2.0-only: excluded from Core; optional user-installed pack
    "psycopg",        # LGPL-3.0-only: excluded from Core; optional PostgreSQL pack
    "psycopg_binary",
    "IPython",
    "jupyter",
]

a = Analysis(
    [str(REPO_ROOT / "src" / "shield_rca" / "v3" / "desktop" / "desktop_app.py")],
    pathex=[str(REPO_ROOT / "src"), str(REPO_ROOT / "configs")],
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
