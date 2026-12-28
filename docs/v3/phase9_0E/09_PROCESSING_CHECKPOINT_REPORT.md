# 09 — Processing Checkpoint Report

`de_checkpoints` stores: `checkpoint_id`, `job_id`, `source_dataset`, `source_fingerprint` (SHA-256), `adapter_version`, `schema_version`, `config_fingerprint`, `committed_batches_json`, `committed_rows`, `output_partitions_json`, `last_stage`, `created_at`.
- Compressed inputs (`.gz`, `.zip`) use committed-batch tracking and verified restart rather than claiming arbitrary byte-offset resume.
- On resume, `worker.py` verifies source fingerprint matches prior checkpoint; mismatch halts with `FAILED` (`SOURCE_MUTATED_SINCE_CHECKPOINT`).
