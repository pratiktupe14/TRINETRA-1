# Phase 9.19.4 — 04 Reproducible Clean Build

Built strictly from scratch into a **new isolated workpath** (`D:\TRINETRA\tmp\packaging_9194\pyi_work`) and **new release staging directory** (`D:\TRINETRA\releases\v3\phase9_19_4\`), without reusing any prior `dist/` or `build/` contents. `D:\TRINETRA\releases\v3\phase9_19_3_1\` was preserved 100% untouched.

## Build Toolchain & Parameters
- **Frontend:** Vite `6.4.3`, `npm run build` → `NPM_RC=0`, `39.48 s` (`1,945` modules, Google Fonts removed).
- **PyInstaller:** `6.22.3` (`D:\TRINETRA\build_tools\venv_pyi\Scripts\python.exe`), Python `3.12.10`, `--noconfirm --clean`, spec `packaging/pyinstaller/trinetra_core.spec` → `PYI_RC=0`, **`529.16 s`** (8m 51s).
- **Portable ZIP:** `System.IO.Compression.ZipFile` (`Optimal`) → `ZIP_OK=True`, **`524.81 s`**.
- **NSIS Installer:** `NSIS v3.13` (`D:\TRINETRA\build_tools\nsis\makensis.exe`), `/SOLID lzma`, `RequestExecutionLevel user`, `/DSTAGE_DIR=D:\TRINETRA\releases\v3\phase9_19_4` → `NSIS_RC=0`, **`885.92 s`**.
- **Temp/Cache Isolation:** `TEMP`/`TMP` directed to `D:\TRINETRA\tmp\packaging_9194\tmp`.

## Verified Phase 9.19.4 Release Artifacts & SHA-256 Hashes
| Artifact | Size (Bytes) | Size (MB) | SHA-256 |
|---|---:|---:|---|
| `dist/TRINETRA-Core/TRINETRA.exe` | 71,538,582 | 68.22 | `ef69833fac2f15eae732ece59b74c9842e4c52146a6a6242b215bc4bbc3ec5a9` |
| `TRINETRA-3.0.0-research-preview-x64-Setup.exe` | 249,808,431 | 238.24 | `8e336f90504b5c37cc3716c49266b0f74a7301cd37ccf7b06fed91cce0ac980b` |
| `TRINETRA-3.0.0-research-preview-x64-Portable.zip` | 482,707,185 | 460.35 | `58ef2134bddfbc01e26bf8183da8fff41bd78893c50249f7d56d00f6bece4819` |
| `sbom_cyclonedx.json` | 41,725 | 0.04 | `ad6e3f654543b375bb446cc1db09dd215cb8923448f9e19a6bc1fa88b47d2011` |
| `THIRD_PARTY_NOTICES.md` | 1,027 | 0.00 | `8858e8cefa20ba46c22fbb2cb60a89c36a1ffc3a6105797bc744502fa5cf21d9` |

`forbidden_hits_count: 0` natively out of PyInstaller (`5,377` files, `1,339.15 MB` uncompressed).
Note: `TRINETRA-3.0.0-research-preview-x64-Portable.zip` shrank by **53.93 MB** vs Phase 9.19.3.1 (`514.28 MB` → `460.35 MB`).
