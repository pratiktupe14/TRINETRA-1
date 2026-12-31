# Export Fidelity & Privacy Validation (All 77 Conversions)

- Total conversion pairs executed: **`77`** (`7` inputs × `11` outputs)
- Passed: **`77 / 77`** (`FAILED = 0`)
  - Structured / tabular / coerced: **`43`**
  - `REPORT_ONLY` (`pdf`, `html`, `md`): **`21`**
  - `LOSSY_CONVERSION` (`txt`): **`13`**
- Security & fidelity checks across representative payload (English, Hindi `हिंदी`, Marathi `मराठी`, leading-zero `'00123'`/`'00007'`, `9007199254740993`, floats, bools, nulls, dates, multiline+quotes+tabs, `=CMD|...` & `@SUM(1,2)` formulas, `password=`/`token=ghp_...` secrets):
  - `secret_leak_count`: **`0`**
  - `unicode_miss_count`: **`0`**
  - `leading_zero_miss_count`: **`0`**
  - Output SHA-256 verified against file bytes on all `77 / 77` outputs.
- `ods`: honestly reported `DEPENDENCY_MISSING` (`odf` not installed).
