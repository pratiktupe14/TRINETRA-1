# 12 — Offline Indicator Intelligence Report
`indicator_catalog.py` validates IPv4, IPv6, domain, URL, SHA-256, SHA-1, and MD5 offline with zero DNS/network calls.
- Fixed `IndicatorType` enum defanging bug discovered in Experiment I (`hxxps://example[.]invalid/path`, `192[.]0[.]2[.]1`).
- Expiration (`EXPIRED`) and revocation (`REVOKED`) verified.
- See [37_security_indicator_lifecycle.svg](../diagrams/37_security_indicator_lifecycle.svg).
