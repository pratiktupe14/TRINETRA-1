# Phase 9.19.4 — 25 Remaining Blockers

| ID | Severity | Blocker / Limitation | Evidence & Recommended Next Step |
|---|---|---|---|
| `BLK-01` | High | **Clean Windows 11 guest VM unavailable (`GUEST_UNAVAILABLE`)** | Host is Windows Home build `26200` with no Hyper-V `Get-VM`, VirtualBox, VMware, WSL, or ISOs. Run `WIN01–WIN30` in a real clean Windows 11 standard-user VM before public GA. |
| `BLK-02` | High | **No Authenticode code signing (`UNSIGNED_RESEARCH_PREVIEW`)** | SmartScreen warnings expected until a real signing certificate is applied. |
| `BLK-03` | High | **Legal license review pending (`LICENSE_REVIEW_PENDING`)** | Review `pySigma` (`LGPL-2.1-only`), `certifi` (`MPL-2.0`), `orjson` (`MPL-2.0 AND ...`) obligations with legal counsel before public binary redistribution. |
| `BLK-04` | Medium | **Transient `warm_2` backend exit (`rc=1`)** | `cold_1` (`15.29 s`) and `warm_3` (`31.93 s`) succeeded, while `warm_2` exited early with `code 1`; add structured stderr log capture inside `data_root/logs/` for packaged crashes and investigate rapid restart cleanup. |
| `BLK-05` | Medium | **2 tiny `threat_intel` JSON seed writes in `_internal/artifacts/`** | `asset_registry.json` (`2,466 B`) and `local_ioc_feed.json` (`3,444 B`) were created under `_internal/artifacts/threat_intel/phase3_0/` during frozen execution (zero DBs leaked). Redirect `threat_intel` stores to `TRINETRA_DATA_ROOT`. |
| `BLK-06` | Medium | **113 hardcoded `D:\TRINETRA` fallback literals across 54 files** | Inventoried in `hardcoded_d_paths.json`; refactor remaining dev fallbacks to `portable_paths.py` before GA. |
| `BLK-07` | Medium | **Full 292 page-button Playwright click suite on packaged runtime not yet executed** | `15/15` domain APIs passed on frozen backend; full per-button UI sweep against packaged sidecar remains pending (`CONTROL_VERIFICATION_COMPLETE = false`). |
| `BLK-08` | Low | **Eager `torch`/`sklearn`/`pandas` imports in `api.main`** | Direct `--run-backend` startup already hit `11.66 s` (`< 15 s`), but PEP 562 lazy `__getattr__` + progressive splash window are needed to achieve `< 3 s` first window / `< 5 s` interactive shell. |
| `BLK-09` | Low | **5 legacy `.joblib` models excluded from safe AI Pack** | Convert `RidgeResidualBaseline` / classical models to safe JSON coefficients or add operator-signed allowlist before shipping an optional AI Pack. |
| `BLK-10` | Low | **Native Tauri / embedded WebView2 missing** | Current shell is `EDGE_APP_MODE` (`msedge.exe --app=`). Rust/Cargo/MSVC or `pywebview` required for native shell. |
| `BLK-11` | Low | **`ods` export & live Npcap capture missing in Core** | `odfpy` absent; `scapy` (`GPL-2.0-only`) intentionally excluded. |
