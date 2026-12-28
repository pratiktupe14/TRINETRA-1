# 08 — CVE Alias Resolution Report
`alias_resolver.py` normalizes CVE, GHSA, PYSEC, CWE, PURL, CPE, and OSV identifiers deterministically using ONLY authoritative source-declared aliases (`EXACT_MATCH`, `SOURCE_DECLARED_ALIAS`, `AMBIGUOUS`, `UNRESOLVED`, `REJECTED`, `WITHDRAWN`). Never merges records based on similar descriptions or product names.
