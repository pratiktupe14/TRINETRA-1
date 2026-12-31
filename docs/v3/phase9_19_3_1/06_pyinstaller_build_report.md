# PyInstaller Build Report

- Spec: `packaging/pyinstaller/trinetra_core.spec` (`onedir`, `runw.exe`, `console=False`, branded `trinetra_icon.ico`).
- Build log: `D:\TRINETRA\tmp\packaging\pyinstaller_build.log`
- Exit code: **`0`** (`PYI_RC=0`), duration: **`1615.17s`**
- Output: `D:\TRINETRA\releases\v3\phase9_19_3_1\dist\TRINETRA-Core\TRINETRA.exe` (`68.26 MB`, `71576582` bytes)
- Post-build fix applied to spec: excluded `psycopg2`, `psycopg2_binary`, and filtered out `configs/artifacts/` and `*.db`/`*.sqlite*`/`*.env`/`*operator_token*`.
