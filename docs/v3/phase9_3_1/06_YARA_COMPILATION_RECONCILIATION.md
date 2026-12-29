# YARA Compilation Reconciliation Report

- **Engine:** `yara-python 4.5.4` (strictly in-memory compilation; **ZERO host scanning**)
- **YARA Community non-index files:** `553` (`12950` defs)
  - Compiled OK: **`479` files** (**`12809` defs**)
  - Deprecated isolated: `66` files (`115` defs)
  - Unsupported module (`androguard`/`cuckoo`, non-deprecated): `1` file (`1` def)
  - Missing dependency/identifier errors: `7` files (`25` defs)
- **Note reconciling prior 48 count:** 47 of the 48 `androguard`/`cuckoo` files resided inside `deprecated/`.
- **Elastic YARA:** Runtime compilation **DISABLED** (`0` compiled in Phase 9.3.1) due to `QUARANTINED_UNCONFIRMED_SOURCE`.
- **Synthetic in-memory fixture test:** `3/5` hits, accuracy `1.0`.
