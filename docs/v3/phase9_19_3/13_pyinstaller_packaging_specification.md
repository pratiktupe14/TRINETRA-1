# PyInstaller Packaging Specification

- File: `packaging/pyinstaller/trinetra_core.spec`
- Mode: **`onedir`** (fast startup, minimal `%TEMP%` extraction), `console=False`, branded `trinetra_icon.ico`.
- Bundles `dist/`, `configs/`, `assets/`, `licenses/THIRD_PARTY_NOTICES.md`.
- Output paths routed to `D:/TRINETRA/releases/v3/phase9_19_3/dist` and `D:/TRINETRA/tmp/phase9_19_3/pyi_work`.
- Status: **SPEC_READY / BUILD_BLOCKED_PREREQUISITE** (`PyInstaller` not installed in `.venv`).
