# Remaining Blockers & Manual Prerequisites

1. **Authenticode code signing:** No certificate available (`UNSIGNED_RESEARCH_PREVIEW`).
2. **Clean Windows guest VM validation:** Unavailable (`CLEAN_MACHINE_NOT_VERIFIED`).
3. **License legal review:** `pySigma` (`LGPL-2.1-only`), `certifi`/`orjson` (`MPL-2.0`), upstream dataset exclusions (`LICENSE_REVIEW_PENDING`).
4. **Full PyInstaller clean rebuild:** Spec updated to exclude `configs/artifacts/` and `psycopg2*`; current distribution sanitized in place and verified zero-leak — a fresh `PyInstaller --clean` rebuild should be run on CI before any public release.
5. **Embedded WebView2 / Tauri native shell:** Requires `pywebview` or Rust/Cargo/MSVC (currently `EDGE_APP_MODE`).
6. **Interactive GUI click-through inside frozen window** & **manual screen-reader audit** pending.
