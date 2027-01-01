# Phase 9.19.5 — 25 Third-Party License Review & 26 Final SBOM

Source CycloneDX SBOM (`packaging/licenses/sbom_cyclonedx.json`, **129** components) and `THIRD_PARTY_NOTICES.md` are bundled inside `_internal/licenses/` and copied to `D:\TRINETRA\releases\v3\phase9_19_5\`.

| Package | Version | License | Status in Phase 9.19.5 Dist |
|---|---|---|---|
| `pySigma` | `1.5.1` | `LGPL-2.1-only` | **INCLUDED** (legal review pending) |
| `certifi` | `2026.11.20` | `MPL-2.0` | **INCLUDED** (legal review pending) |
| `orjson` | `3.13.0` | `MPL-2.0 AND (Apache-2.0 OR MIT)` | **INCLUDED** (legal review pending) |
| `torch` | `2.14.0+cpu` | Apache-2.0 / BSD / MIT / BSL | **INCLUDED** (CPU-only) |
| `scapy` | `2.8.0` | `GPL-2.0-only` | **EXCLUDED** |
| `psycopg` / `psycopg-binary` | `3.3.11` | `LGPL-3.0-only` | **EXCLUDED** |
| `psycopg2` | N/A | `LGPL-3.0` | **EXCLUDED** |

**`LICENSE_REVIEW_PENDING = true`**, **`SIGNING_PENDING = true`** (`UNSIGNED_RESEARCH_PREVIEW`). No fake publisher identity generated; SmartScreen never bypassed.
