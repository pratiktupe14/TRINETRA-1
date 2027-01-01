# Phase 9.19.6 — 27 Export Fidelity & 28 Unicode Rendering Report

Complete **`7 × 11 = 77`-cell conversion matrix** saved in `docs/v3/phase9_19_6/26_UNIVERSAL_VIEWER_MATRIX.csv`:
- **Pass rate:** **`77 / 77` PASS**
- **English / हिंदी / मराठी Unicode preservation (`unicode_all_ok`):** **`True`**
- **Secret redaction (`redact_all_ok`):** **`True`**
- **Formula injection neutralization (`fml_all_ok`):** **`True`**
- **Input formats (7):** `csv`, `tsv`, `json`, `jsonl`, `xlsx`, `parquet`, `txt`
- **Output formats (11):** `csv`, `tsv`, `json`, `jsonl`, `xlsx`, `parquet`, `txt`, `html`, `pdf`, `md`, `yaml` (`ods` = `DEPENDENCY_MISSING`)
- **Lossless vs presentation-only separation:** `parquet`/`json`/`jsonl` round-trips are `LOSSLESS_CONVERSION`; `pdf`/`html`/`md` are `REPORT_ONLY`; `txt` is `LOSSY_CONVERSION`.
- **PDF Devanagari font:** Windows system `Nirmala.ttc` (not redistributed inside `_internal/` due to OS font licensing).
