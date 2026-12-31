# Phase 9.19.4 — 21 License and SBOM Review

Source SBOM (`packaging/licenses/sbom_cyclonedx.json`, **129** components) and `THIRD_PARTY_NOTICES.md` are bundled inside `_internal/licenses/` and copied to the release directory.

## Key Package Inclusion & Exclusion Verification (Actual Phase 9.19.4 Distribution)
| Package | Version (SBOM) | License | Required Action | Actual Packaged Dist Status |
|---|---|---|---|---|
| `pySigma` | `1.5.1` | `LGPL-2.1-only` | Include + notice | **INCLUDED** (`sigma: AVAILABLE` in frozen `--about-json`) |
| `certifi` | `2026.11.20` | `MPL-2.0` | Include + notice | **INCLUDED** (`_internal/certifi`) |
| `orjson` | `3.13.0` | `MPL-2.0 AND (Apache-2.0 OR MIT)` | Include + notice | **INCLUDED** (`_internal/orjson`) |
| `torch` | `2.14.0+cpu` | Apache-2.0 / BSD / MIT / BSL | Include | **INCLUDED** (`365.14 MB`, CPU-only) |
| `pyarrow` | `27.0.0` | `Apache-2.0` | Include | **INCLUDED** (`84.74 MB`) |
| `duckdb` | `2.0.1` | `MIT License` | Include | **INCLUDED** (`duckdb: AVAILABLE`) |
| `polars` | `2.2.0` | MIT-style (`Ritchie Vink`) | Include | **INCLUDED** (`polars: AVAILABLE`) |
| `reportlab` | `5.2.0` | `BSD` | Include | **INCLUDED** (`reportlab: AVAILABLE`) |
| `openpyxl` | `3.1.5` | `MIT` | Include | **INCLUDED** (`openpyxl: AVAILABLE`) |
| `PyYAML` | `6.0.4` | `MIT` | Include | **INCLUDED** (`yaml: AVAILABLE`) |
| `yara-python` | `4.5.4` | `Apache 2.0` | Include | **INCLUDED** (`yara: AVAILABLE`) |
| `scapy` | `2.8.0` | `GPL-2.0-only` | **EXCLUDE** | **EXCLUDED** (verified absent in `_internal`) |
| `psycopg` | `3.3.11` | `LGPL-3.0-only` | **EXCLUDE** | **EXCLUDED** (verified absent in `_internal`) |
| `psycopg-binary` | `3.3.11` | `LGPL-3.0-only` | **EXCLUDE** | **EXCLUDED** (verified absent in `_internal`) |
| `psycopg2` | N/A | `LGPL-3.0` | **EXCLUDE** | **EXCLUDED** (explicitly excluded in spec) |

## Legal Review & Code Signing Status
- **`LICENSE_REVIEW_PENDING = true`** — Formal legal counsel review of `LGPL-2.1-only` (`pySigma`) and `MPL-2.0` (`certifi`, `orjson`) redistribution obligations is **pending**; do not represent as legally cleared for commercial/public redistribution.
- **`SIGNING_PENDING = true`** — No Authenticode certificate is configured; binaries retain **`UNSIGNED_RESEARCH_PREVIEW`**.
