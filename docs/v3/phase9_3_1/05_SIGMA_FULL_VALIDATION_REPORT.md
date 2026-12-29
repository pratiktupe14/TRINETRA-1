# Full SigmaHQ Corpus Validation Report

- **Engine:** `pySigma 1.5.1` + `yaml.safe_load`
- **Total rules parsed & AST-validated:** **`3156 / 3156`** (`0` YAML errors, `0` AST errors)
- **Active boolean-subset evaluator supported:** **`2786`**
- **Elapsed time (full corpus audit):** `64.07s`
- **By folder:** `{"rules": {"total_yml": 2338, "parsed_rules": 2338, "pysigma_ast_ok": 2338}, "rules-emerging-threats": {"total_yml": 475, "parsed_rules": 475, "pysigma_ast_ok": 475}, "rules-threat-hunting": {"total_yml": 141, "parsed_rules": 141, "pysigma_ast_ok": 141}, "rules-compliance": {"total_yml": 3, "parsed_rules": 3, "pysigma_ast_ok": 3}, "rules-placeholder": {"total_yml": 25, "parsed_rules": 25, "pysigma_ast_ok": 25}, "deprecated": {"total_yml": 174, "parsed_rules": 174, "pysigma_ast_ok": 174, "pipe_aggregation": 1}}`
- **Condition features:** `{"quantifier_of": 1244, "boolean_not": 612, "pipe_aggregation": 1, "timeframe": 1}`
- **Top modifiers:** `{"contains": 3533, "endswith": 2717, "all": 898, "startswith": 521, "re": 171, "windash": 66, "expand": 44, "cidr": 41, "i": 15, "base64offset": 8, "fieldref": 5, "wide": 2, "base64": 1}`
