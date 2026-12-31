# License & SBOM Verification

- Copyleft exclusions verified inside sanitized `TRINETRA-Core\`: **`scapy = 0`**, **`psycopg* = 0`** (after catching & removing `psycopg2` + `psycopg2_binary.libs` and updating `trinetra_core.spec`).
- Remaining copyleft/weak-copyleft review items: `pySigma==1.5.1` (`LGPL-2.1-only`), `certifi==2026.11.20` (`MPL-2.0`), `orjson==3.13.0` (`MPL-2.0 AND (Apache-2.0 OR MIT)`).
- Release SBOM & notices copied into `D:\TRINETRA\releases\v3\phase9_19_3_1\` and hashed in `SHA256SUMS.txt`.
- Classification: **`LICENSE_REVIEW_PENDING`**.
