# TRINETRA v3.0 — Phase 9.3 Dataset & Dependency Verification

**Date (UTC):** 2026-12-29  
**Dependencies Installed into `.venv`:** `pySigma 1.5.1`, `PyYAML 6.0.4`, `yara-python 4.5.4` (cache redirected to `D:\TRINETRA\tmp\pip_cache`).  

## Verified Sources (`D:\TRINETRA\dataset\07_detection_rules\`)

| Source ID | Location | Format | Integrity / Hash | Rule Files | Unique IDs/Defs | Engine Validation | License / Safety |
| --- | --- | --- | --- | ---: | ---: | --- | --- |
| `sigma_hq` | `sigma/sigma-master/sigma-master/` | Extracted YAML tree (`4,672` files, `45,003,775` B) | `FULL_LOCAL_YAML_VERIFIED` · tree SHA-256 `8dd8494a...1e2d` | `3,156` (`2,982` active/hunting/etc + `174` deprecated) | `3,156` unique IDs (`0` dups) | `300/300` `pySigma 1.5.1` AST OK (`0` warnings) | `DRL 1.1`; helper `.sh`/`.py` never executed |
| `elastic_protection_toml` | `elastic_protection/Unconfirmed 692008.crdownload` (dup `715650` preserved) | ZIP inside `.crdownload` (`3,355,698` B) | `CRC_OK_UNCONFIRMED_CRDOWNLOAD_FILENAME` · SHA-256 `5ca35cb4...3521d` | `1,341` | `1,332` unique IDs (`9` `cross-platform`/`macos` pairs) | `1,341/1,341` `tomllib` OK (`0` errors) | Elastic License 2.0 (`RESTRICTED`); `1,984` `kill_process` suppressed; `.crdownload` untouched |
| `elastic_protection_yara` | Same archive | YARA (`.yar`) | Same SHA-256 | `1,074` | `3,154` unique rule defs | `250/250` `yara-python 4.5.4` sample-compiled OK (`0` errors) | Elastic License 2.0 (`RESTRICTED`); zero host scan |
| `yara_community` | `yara_community/rules-master.zip` (`1,676,832` B) | ZIP | `ARCHIVE_ZIP_CRC_OK` · SHA-256 `c7e686d2...43139` | `553` non-index (`13` index excluded) | `12,950` unique rule defs | `247` compiled OK, `3` errors, `48` skipped (`androguard`/`cuckoo`) | `GPL-2.0`; `index_gen.sh` & 3 `.eml` never executed/opened |

## Versioned Manifests Preserved

- Historical (untouched): `D:\TRINETRA\dataset\13_reports\pre_phase9_final\TRINETRA_V3_FINAL_SHA256_MANIFEST.json`
- Pre-Phase 9.3 v1: `D:\TRINETRA\dataset\11_metadata\manifests\TRINETRA_V3_DETECTION_SHA256_MANIFEST_v20261229.json`
- Phase 9.3 v2 (incl. SigmaHQ tree hash & installed engines): `D:\TRINETRA\dataset\11_metadata\manifests\TRINETRA_V3_DETECTION_SHA256_MANIFEST_v20261229_r2.json`
