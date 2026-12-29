# Elastic Protection Artifacts — Dataset Reconciliation Report

**Audit Date (UTC):** 2026-12-29  
**Dataset ID:** `elastic_protection`  
**Expected Path:** `07_detection_rules/elastic_protection/protections-artifacts-main.zip`  
**Actual Files Present:**
- `07_detection_rules/elastic_protection/Unconfirmed 692008.crdownload` (`3,355,698` bytes, 2026-12-29)
- `07_detection_rules/elastic_protection/Unconfirmed 715650.crdownload` (`3,355,698` bytes, 2026-12-28)

**Registry Status:** `CRC_OK_UNCONFIRMED_CRDOWNLOAD_FILENAME`  
**API Availability Status:** `UNCONFIRMED_DOWNLOAD`  

---

## 1. Duplicate & Integrity Comparison

| Check | `Unconfirmed 692008.crdownload` | `Unconfirmed 715650.crdownload` |
| --- | --- | --- |
| File size (bytes) | `3,355,698` | `3,355,698` |
| SHA-256 | `5ca35cb44ed9388b29a4e46d6ad114395cd2269d9bd32bd07db2cf5edc33521d` | `5ca35cb44ed9388b29a4e46d6ad114395cd2269d9bd32bd07db2cf5edc33521d` |
| Bit-identical? | **Yes** (`sha256_a == sha256_b`) | **Yes** |
| Valid ZIP container | `True` | `True` |
| Full CRC (`zipfile.testzip()`) | `PASS` (`None` bad members) | `PASS` (`None` bad members) |
| Top-level archive directory | `protections-artifacts-main/` | `protections-artifacts-main/` |
| Total archive entries | `2,449` (`2,435` files) | `2,449` (`2,435` files) |
| Unsafe paths (`..`, absolute, drive) | `0` | `0` |

**Preservation Notice:** Neither `.crdownload` file was renamed, moved, or deleted during this audit. Both remain intact pending explicit operator authorization.

## 2. Archive Extension Breakdown

| Extension | File Count | Role |
| --- | ---: | --- |
| `.toml` | `1,341` | Elastic Security behavior rules (EQL) |
| `.yar` | `1,074` | Elastic Security YARA signatures |
| `.md` | `13` | Documentation & issue templates |
| `(no_ext)` | `2` | `.gitattributes`, `.gitignore` |
| `.yml` | `1` | `.github/workflows/duplicate_issue.yml` |
| `.txt` | `1` | `LICENSE.txt` (Elastic License 2.0) |
| `.lua` | `1` | `ransomware/artifact.lua` **(DO NOT EXECUTE)** |
| `.ps1` | `1` | `ransomware/testing/mock_ransomware.ps1` **(DO NOT EXECUTE)** |
| `.py` | `1` | `ransomware/testing/mock_ransomware.py` **(DO NOT EXECUTE)** |

## 3. Rule-Level Inventory (Read-Only, Deduplicated)

### A. Behavior Rules (`.toml` — EQL)

- **Parsed (Python 3.12 `tomllib`):** `1,341 / 1,341` (`0` parse errors)
- **Imported into TRINETRA runtime:** `0`
- **Engine-compiled / executed (EQL runtime):** `0` (no EQL engine installed; read-only metadata only)
- **Unique `rule.id` UUIDs:** `1,332`
- **Duplicate `rule.id` pairs:** `9` (every duplicate is an exact `cross-platform/` vs `macos/` pair)
- **Rules with EQL `query`:** `1,341` (`488` `sequence` rules)
- **Rules with `[[threat]]` block:** `1,341` (`1,333` with explicit `Txxxx`/`Txxxx.xxx` regex matches)
- **Unique MITRE ATT&CK IDs:** `248` (`100` techniques + `148` subtechniques) across **12 tactics**
- **Top tactics:** Defense Evasion (`628`), Execution (`478`), Command and Control (`215`), Persistence (`140`), Privilege Escalation (`128`), Initial Access (`124`), Credential Access (`114`), Discovery (`40`), Lateral Movement (`32`), Impact (`30`), Collection (`26`), Exfiltration (`7`)
- **Rule subdirectories:** `windows` (`785`), `macos` (`278`), `linux` (`242`), `cross-platform` (`36`)
- **OS targets (`rule.os_list`):** `windows` (`803`), `macos` (`304`), `linux` (`270`)
- **EQL event sources referenced:** `process` (`874`), `file` (`264`), `api` (`176`), `library` (`129`), `network` (`105`), `registry` (`83`), `any` (`49`), `dns` (`30`), `authentication` (`7`)
- **Embedded `[[actions]]` entries:** `1,984` `kill_process` entries — **never auto-execute** (TRINETRA maintains `SAFE_MODE=True` and `HOST_DISABLED`).

**Duplicate `rule.id` pairs (all `cross-platform/` vs `macos/`):**
1. `04a04478-10b8-4b3f-a4e1-fe0c49c0f65b` — `credential_access_bun_script_attempted_to_access_imds_metadata.toml`
2. `0f46cf1b-2c9f-4d56-8073-08b41bac72b4` — `credential_access_suspicious_trufflehog_execution_via_nodejs.toml`
3. `1059825f-8f64-4b69-a398-2a54003d1946` — `defense_evasion_node_script_execution_and_immediate_deletion.toml`
4. `2454d6fc-1ff8-4a59-8bcf-d6e8c4bb2c09` — `collection_data_encrypted_and_archived.toml`
5. `8d439fa0-a386-4dc8-a5ce-daa669a80fc5` — `initial_access_bun_runtime_dropped_and_executed_via_node.js.toml`
6. `a8c3e891-4f2d-4b7e-9c1a-6e5d8b2f0a43` — `credential_access_potential_cloud_credential_harvesting_via_bun.toml`
7. `ad058e28-8504-4bfe-9b91-22d24d903ede` — `initial_access_potential_execution_via_vs_code_tasks.toml`
8. `d2f85eb5-4ea2-484e-82a1-98399a532f97` — `credential_access_potential_credential_harvesting_via_python.toml`
9. `ef2c037d-2fc9-4fdd-820b-9153533e50de` — `initial_access_shell_or_suspicious_process_spawned_by_ray_worker.toml`

### B. YARA Signatures (`.yar`)

- **Files:** `1,074` (`1,074` heuristic-valid with `rule` + `condition` + `strings` + `meta`)
- **Rule definitions:** `3,154` (`3,154` unique rule names, `0` duplicates)
- **Imported into TRINETRA runtime:** `0`
- **Engine-compiled (`yara-python`):** `0` (`yara-python` not installed)
- **OS distribution:** `windows` (`750`), `linux` (`249`), `macos` (`49`), `multi` (`26`)
- **Top families:** `Windows_VulnDriver` (`363`), `Windows_Trojan` (`218`), `Linux_Trojan` (`95`), `Linux_Exploit` (`57`), `Windows_Ransomware` (`55`), `Windows_Hacktool` (`50`), `Windows_Rootkit` (`28`), `MacOS_Trojan` (`25`), `Linux_Ransomware` (`24`), `Linux_Cryptominer` (`23`)
- **Creation date range:** `2019-08-02` to `2026-12-08` (max `last_modified`: `2026-12-21`)
- **MITRE ATT&CK IDs inside `.yar` files:** `0`
- **Note on `.yml` file:** Only `.github/workflows/duplicate_issue.yml` exists (CI workflow, not a detection rule).

## 4. Provenance, Licensing & Safety Constraints

- **Source:** `https://github.com/elastic/protections-artifacts`
- **License:** `Elastic License 2.0` (`RESTRICTED` commercial-use status; read-only research catalog only until license review).
- **Hazardous / Executable Members (Never Execute):**
  - `protections-artifacts-main/ransomware/artifact.lua`
  - `protections-artifacts-main/ransomware/testing/mock_ransomware.ps1`
  - `protections-artifacts-main/ransomware/testing/mock_ransomware.py`

## 5. Pending Operator Decisions

1. Authorize renaming one verified `.crdownload` copy (e.g., `Unconfirmed 692008.crdownload`) to `protections-artifacts-main.zip`.
2. Decide whether to quarantine or remove the bit-identical duplicate `Unconfirmed 715650.crdownload` (no action taken automatically).
3. Keep `elastic_protection` read-only / non-executing until EQL translation and `kill_process` suppression guards are implemented in Phase 9.3.
