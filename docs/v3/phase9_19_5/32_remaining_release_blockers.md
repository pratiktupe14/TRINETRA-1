# Phase 9.19.5 — 32 Remaining Release Blockers

| ID | Severity | Blocker | Notes |
|---|---|---|---|
| `BLK-01` | High | **Clean Windows 11 guest VM unavailable (`CLEAN_WINDOWS_NOT_VERIFIED`)** | Windows Home build `26200` has no Hyper-V `Get-VM`, VirtualBox, VMware, WSL, or ISOs. |
| `BLK-02` | High | **No Authenticode signing (`UNSIGNED_RESEARCH_PREVIEW`)** | SmartScreen warning expected until real signing cert is applied. |
| `BLK-03` | High | **Legal license & model redistribution review pending (`LICENSE_REVIEW_PENDING`)** | Review `pySigma` (`LGPL-2.1-only`), `certifi` (`MPL-2.0`), `orjson`, and dataset-derived model weights before public distribution. |
| `BLK-04` | Medium | **Full 292 page-button Playwright click sweep on frozen executable pending** | `15/15` domains + `10/10` packaged AI Pack inference verified; exhaustive per-button UI sweep not rerun inside `EDGE_APP_MODE`. |
| `BLK-05` | Closed | ~~`_internal/artifacts/` threat_intel JSON writes~~ | **RESOLVED in Phase 9.19.5** (`TRINETRA_IOC_STORE_PATH`, `TRINETRA_ASSET_STORE_PATH` isolated; `_internal/artifacts` = `False`). |
| `BLK-06` | Medium | **113 hardcoded `D:\TRINETRA` fallback literals across 54 files** | Refactor legacy dev fallbacks to `portable_paths.py` before GA. |
| `BLK-07` | Low | **3 legacy `.joblib` models unsupported for safe AI Pack** | `IsolationForest`, `LOF`, `OneClassSVM` intentionally excluded without untrusted pickle. |
| `BLK-08` | Low | **Native Tauri / embedded WebView2 shell & `<3s` window target** | Active runtime is `EDGE_APP_MODE`; Core backend readiness met `<15s` (`10.66s` median). |
| `BLK-09` | Low | **`.ods` export & live Npcap capture excluded from Core** | `odfpy` absent; `scapy` (`GPL-2.0-only`) excluded. |
