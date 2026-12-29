# Phase 9.3.1 Known Limitations

1. **Elastic Protection Artifacts unconfirmed:** Both bit-identical `.crdownload` files remain untouched pending official ZIP verification; quarantined (`compiled_count=0`).
2. **Operational validation = `0.0%`:** Coverage denominators 6–7 reflect harmless synthetic fixtures; denominator 8 (live operational SOC validation) is honestly `0/706`.
3. **Production accuracy = `INSUFFICIENT_GROUND_TRUTH`:** Synthetic fixture scores (Precision `1.00`, Recall `1.00` on `n=1,030`) confirm evaluator semantics only, not real-world detection performance.
4. **Complex Sigma conditions:** Piped aggregations (`|`), `timeframe`, `near`, and unsupported modifiers return explicit `UNSUPPORTED`.
5. **YARA Community optional modules & legacy rules:** 1 non-deprecated file (`androguard`/`cuckoo`) skipped; 7 non-deprecated files (`25` defs) fail with missing dependency/identifier; 66 deprecated files isolated.
6. **Licensing:** Elastic License 2.0 (`RESTRICTED`) & GPL-2.0 (`COPYLEFT_GPL2`) remain local research-only.
7. **Safety posture:** `SAFE_MODE=True`, `HOST_DISABLED`, `DESIGN_ONLY_DISABLED`.
