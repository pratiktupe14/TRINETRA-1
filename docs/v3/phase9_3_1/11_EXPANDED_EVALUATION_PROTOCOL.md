# Expanded Scientific Evaluation Protocol

- **Splits separated:** `HELD_OUT_TEST_FIXTURES` (1,000 varied benign + 20 deterministic positive + 10 filter-excluded negative), separate 10 missing-field checks, separate unsupported pipe rule check, separate malformed YAML check, and `UNLABELED_DATASET` (LogHub/LANL adapters).
- **Random seed:** `20261229` (reproducible).
- **Zero ML training; zero ground-truth leakage into detection inputs; zero unlabeled events treated as benign.**
- **Explicit warning:** Fixture metrics validate engine correctness only — NOT production endpoint detection accuracy.
