# Phase 9.19.4 — 24 Final Regression Report

Every command below was executed directly after all final Phase 9.19.4 source edits. No failed and successful reruns were combined.

| Gate / Command | Exit Code | Elapsed | Measured Result |
|---|---:|---:|---|
| `pytest tests/test_phase9_19_4_validation.py -q` | `0` | `11.28 s` | `7 passed` |
| `npm run build` | `0` | `39.48 s` | `1,945` modules built, `0` Google Fonts / CDN URLs |
| `START_TRINETRA.bat -CheckOnly` | `0` | `~65 s` | `DB_OK version=2 incidents=257 tables=12 chain_valid=True` |
| Clean PyInstaller (`--noconfirm --clean`) | `0` | `529.16 s` | `TRINETRA.exe` `68.22 MB`, `5,377` files, `0` native leaks |
| Portable ZIP (`Optimal`) | `0` | `524.81 s` | `460.35 MB` (`482,707,185` B) |
| NSIS `Setup.exe` (`v3.13`, `/SOLID lzma`) | `0` | `885.92 s` | `238.24 MB` (`249,808,431` B) |
| Frozen `--version-json` / `--about-json` / `--smoke-test` | `0` / `0` / `0` | `58.3s` / `19.5s` / `19.9s` | `10/10` modules `AVAILABLE`, `MODEL_PACK_UNAVAILABLE` |
| Frozen `--smoke-with-backend --profile-startup` (`cold_1`, `warm_2`, `warm_3`) | `0` / `1` / `0` | `36.7s` / `51.3s` / `56.1s` | `cold_1` `15,292.6 ms`; `warm_2` transient `rc=1` (honestly recorded); `warm_3` `31,928.4 ms` |
| Frozen `--run-backend` 15-domain + auth probe | `0` | `39 s` | Ready in `11,656.0 ms`, `15/15` HTTP 200, `401` enforced, port released |
| Universal Viewer 11-format matrix | `0` | `77 s` | `11/11` `OK` (Unicode, redaction, formula safe, leading zeros) |
| Isolated NSIS install / smoke / uninstall | `0` / `0` / `0` | `196.0s` / — / `3.6s` | `90.8 ms` smoke, user DB & report preserved |
| **Full single-pass `pytest -q`** | **`0`** | **`306.44 s`** | **`826 passed in 306.44s (0:05:06), 0 failed, 0 skipped, 0 warnings`** |
| Protected artifacts SHA-256 (post-run) | `0` | — | **`9/9` MATCH** |
| Phase 9.19.3.1 release SHA-256 (post-run) | `0` | — | **`5/5` MATCH (untouched)** |
