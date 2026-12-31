# Isolated Installer Test Matrix (`INST01–INST20`)

- Silent per-user install to `D:\TRINETRA\tmp\packaging\isolated_install test`: **`INST_RC=0`** (`59,077.4 ms`, zero admin/UAC).
- `INSTALLED_EXE=True`, `UNINSTALLER=True`, `INSTALLED_FILES=5430`, `INSTALLED_MB=1339.96 MB`.
- Installed `TRINETRA.exe --mode installed --smoke-test`: **`INST_SMOKE_RC=0`**, **`SMOKE_OK` in `34.7 ms`**.
- `USER_DB_BEFORE_UNINST=True`.
- Clean-machine Windows guest test: **`CLEAN_MACHINE_NOT_VERIFIED`**.
