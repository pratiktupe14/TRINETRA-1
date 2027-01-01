# Phase 9.19.7 — 30 Signing and License Review

- **`CODE_SIGNING_VERIFIED = FALSE` (`SIGNING_PENDING`, `UNSIGNED_RESEARCH_PREVIEW`)**: No valid Authenticode signing certificate is configured. SmartScreen warnings are expected; no fake publisher identity generated; SmartScreen never bypassed.
- **`LICENSE_REVIEW_COMPLETE = FALSE` (`LICENSE_REVIEW_PENDING`)**: Formal legal counsel review pending for `pySigma` (`LGPL-2.1-only`), `certifi` (`MPL-2.0`), `orjson` (`MPL-2.0 AND (Apache-2.0 OR MIT)`), and dataset-derived model weights.
- **Excluded libraries (verified absent from Core):** `scapy` (`GPL-2.0-only`), `psycopg` / `psycopg-binary` (`LGPL-3.0-only`), `psycopg2`.
- **SBOM:** `sbom_cyclonedx.json` (`129` components, `41,725` B, SHA-256 `ad6e3f654543b375bb446cc1db09dd215cb8923448f9e19a6bc1fa88b47d2011`).
