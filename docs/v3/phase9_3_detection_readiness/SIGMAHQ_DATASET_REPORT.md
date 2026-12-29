# SigmaHQ Detection Rules — Dataset Reconciliation Report

**Audit Date (UTC):** 2026-12-29  
**Dataset ID:** `sigma_hq`  
**Expected Path:** `07_detection_rules/sigma/sigma-master.zip`  
**Actual Path State:** `07_detection_rules/sigma/` — **EMPTY**  
**Registry Status:** `MISSING_EMPTY_FOLDER`  
**API Availability Status:** `MISSING`  

---

## 1. Discovery Summary

- Inspected `D:\TRINETRA\dataset\07_detection_rules\sigma\` directly: **0 files present**.
- Searched `D:\TRINETRA\dataset\` recursively for `*sigma*`: **0 matches**.
- Inspected the user's `Downloads` folder for newly downloaded SigmaHQ archives: **0 matches** (only unrelated image files dated 2026-12-22 were present).
- Checked `pySigma` runtime availability in `.venv`: **`False`** (not installed).

## 2. Integrity & Rule Inventory

Because `sigma-master.zip` is **not present on disk**, no archive integrity or rule-level metrics exist. All counts are recorded explicitly as zero/unmeasured:

| Metric | Measured Value |
| --- | ---: |
| Archive present | No (`0` files) |
| Compressed size (bytes) | `0` |
| SHA-256 | `N/A` |
| CRC validation | `NOT_APPLICABLE_MISSING` |
| Unsafe archive paths | `N/A` |
| Imported into TRINETRA runtime | `0` |
| Parsed (metadata only) | `0` |
| Syntax/heuristic valid | `0` |
| Engine-compiled (`pySigma`) | `0` |
| MITRE ATT&CK mappings extracted | `0` |

## 3. Provenance & License Notes

- **Canonical Upstream Source:** `https://github.com/SigmaHQ/sigma`
- **Expected License:** Detection Rule License 1.1 (`DRL 1.1`) — requires attribution and verification of redistribution terms prior to bundling.
- **Historical Status:** Previously recorded as `MISSING_EMPTY_FOLDER` in `TRINETRA_V3_FINAL_DATASET_REGISTRY.json`; status remains unchanged.

## 4. Required Operator Action

1. Download `sigma-master.zip` (or a pinned release archive) from `https://github.com/SigmaHQ/sigma` into:
   `D:\TRINETRA\dataset\07_detection_rules\sigma\sigma-master.zip`
2. Re-run archive SHA-256, CRC, unsafe-path, and YAML metadata inventory checks before updating `sigma_hq` status to verified.
3. Do not treat SigmaHQ as available for Phase 9.3 correlation until archive integrity verification succeeds.
