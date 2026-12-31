# Windows Installer Architecture

- File: `packaging/installer/trinetra_research_preview.nsi`
- Target artifact: `TRINETRA-3.0.0-research-preview-x64-Setup.exe`
- Per-user install (`RequestExecutionLevel user`, default `$LOCALAPPDATA\Programs\TRINETRA`), LZMA compression, Unicode, Start menu + optional Desktop shortcut, HKCU Uninstall registry entry.
- Zero privileged services, zero auto-boot persistence, zero antivirus changes, **preserves `$LOCALAPPDATA\TRINETRA\` on uninstall**.
- Status: **SCRIPT_READY / COMPILE_BLOCKED_PREREQUISITE** (`makensis` not installed); signing status: **`UNSIGNED_RESEARCH_PREVIEW`**.
