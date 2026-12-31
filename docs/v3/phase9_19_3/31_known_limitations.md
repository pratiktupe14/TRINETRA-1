# Known Limitations

- `PyInstaller`, `NSIS (makensis)`, `Inno Setup`, `Rust/Cargo`, and `MSVC Build Tools` are not installed on this host (`C:` `10.46 GB` free) — executable & installer binaries were NOT compiled.
- No clean Windows guest VM available (`GUEST_UNAVAILABLE`) for clean-machine install/upgrade/uninstall testing.
- No Authenticode code-signing certificate (`UNSIGNED_RESEARCH_PREVIEW`).
- `6` copyleft/weak-copyleft packages flagged (`scapy` GPL-2.0-only, `psycopg`/`psycopg-binary` LGPL-3.0-only, `pySigma` LGPL-2.1-only, `certifi`/`orjson` MPL-2.0).
- Remaining historical/research scripts still reference `D:\TRINETRA` (`266` `RESEARCH_ONLY`, `48` `EXTERNAL_DATASET`, `15` `DEVELOPMENT_ONLY`).
- Manual screen-reader audit remains `MANUAL_SCREEN_READER_PENDING`.
