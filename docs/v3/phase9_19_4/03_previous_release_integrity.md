# Phase 9.19.4 — 03 Previous Release Integrity (`phase9_19_3_1`)

The previous Phase 9.19.3.1 release directory (`D:\TRINETRA\releases\v3\phase9_19_3_1\`) was preserved **100% untouched**. All 5 SHA-256 entries in `SHA256SUMS.txt` matched on disk prior to Phase 9.19.4 build execution:

| Artifact | Size (Bytes) | SHA-256 (Verified) | Status |
|---|---:|---|---|
| `dist/TRINETRA-Core/TRINETRA.exe` | 71,576,582 | `be5945d35d319bb4bddbb1540cf3181779b64fd1051fb7113ca1fa75b3f615b3` | MATCH |
| `TRINETRA-3.0.0-research-preview-x64-Setup.exe` | 250,003,636 | `de80f74424ba3e166c348d9faac9eccb4cf317b9774ba652a1620ae0c896427e` | MATCH |
| `TRINETRA-3.0.0-research-preview-x64-Portable.zip` | 539,258,710 | `f6d87929e4fdc1c4d915e5f36d3ef714f770f8130574369eb7c5b7f3923a32f2` | MATCH |
| `sbom_cyclonedx.json` | 41,725 | `ad6e3f654543b375bb446cc1db09dd215cb8923448f9e19a6bc1fa88b47d2011` | MATCH |
| `THIRD_PARTY_NOTICES.md` | 1,027 | `8858e8cefa20ba46c22fbb2cb60a89c36a1ffc3a6105797bc744502fa5cf21d9` | MATCH |

Recursive scan of `D:\TRINETRA\releases\v3\phase9_19_3_1\dist\TRINETRA-Core\` confirmed **0** leaked `.db`, `.sqlite`, `.env`, `operator_token`, `scapy`, `psycopg*`, `.pt`, or `.joblib` files in the sanitized 9.19.3.1 distribution.
Phase 9.19.4 stages all fresh outputs separately under `D:\TRINETRA\releases\v3\phase9_19_4\`.
