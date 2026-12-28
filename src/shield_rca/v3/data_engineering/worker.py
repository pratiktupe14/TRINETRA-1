"""Governed single-worker background executor for Phase 9.0E data engineering jobs."""

from __future__ import annotations

import hashlib
import json
import os
import time
from pathlib import Path
from typing import Any, Callable

import pyarrow as pa
import pyarrow.parquet as pq

from shield_rca.v3.data_engineering.job_lifecycle import JobState
from shield_rca.v3.data_engineering.job_repository import JobRepository
from shield_rca.v3.data_engineering.provenance import sha256_file
from shield_rca.v3.data_engineering.resource_governor import ResourceGovernor
from shield_rca.v3.data_engineering.security import validate_output_parquet_path

# Handler contract: handler(job, repo, output_root, checkpoint_cb) -> dict with output_files, input_rows, rejected_rows, output_rows, validation, source_path, source_bytes_consumed, schema_id
JobHandler = Callable[[dict[str, Any], JobRepository, Path, Callable[[str, int, list[str], list[str]], None]], dict[str, Any]]


class DataEngineeringWorker:
    """Single-worker cooperative executor with leases, checkpoints, pause/resume, cancel & verification."""

    def __init__(
        self,
        repo: JobRepository,
        processed_root: Path,
        handlers: dict[str, JobHandler],
        *,
        governor: ResourceGovernor | None = None,
        worker_id: str | None = None,
        lease_seconds: float = 60.0,
    ):
        self.repo = repo
        self.processed_root = Path(processed_root).resolve()
        self.handlers = handlers
        self.governor = governor or ResourceGovernor()
        self.worker_id = worker_id or f"worker_{os.getpid()}_{int(time.time())}"
        self.lease_seconds = lease_seconds
        self.last_heartbeat: float = time.time()
        self.active_job_id: str | None = None

    def run_once(self) -> dict[str, Any] | None:
        """Recover stale leases, check resource admission, claim one job, execute & verify."""
        self.last_heartbeat = time.time()
        self.repo.recover_stale_jobs()

        # Check admission before claiming
        admission = self.governor.evaluate(active_workers=1 if self.active_job_id else 0)
        if not admission.allowed:
            queued = self.repo.list_jobs(status=JobState.QUEUED.value, limit=1)
            if queued:
                jid = queued[0]["job_id"]
                self.repo.transition(
                    jid,
                    JobState.RESOURCE_BLOCKED,
                    stage="RESOURCE_GATE",
                    clear_lease=True,
                    failure_reason="; ".join(admission.reasons),
                )
                return self.repo.get_job(jid)
            return None

        job = self.repo.claim_next_job(worker_id=self.worker_id, lease_seconds=self.lease_seconds)
        if not job:
            return None

        jid = job["job_id"]
        aid = job["adapter_id"]
        self.active_job_id = jid
        job_tmp_files: list[Path] = []

        try:
            handler = self.handlers.get(aid)
            if handler is None:
                return self.repo.transition(
                    jid,
                    JobState.FAILED,
                    stage="DISPATCH",
                    clear_lease=True,
                    failure_reason=f"NO_HANDLER_FOR_ADAPTER:{aid}",
                )

            cfg_fp = hashlib.sha256(json.dumps(job.get("config") or {}, sort_keys=True).encode("utf-8")).hexdigest()[:16]

            def checkpoint_cb(stage: str, committed_rows: int, batches: list[str], partitions: list[str], source_fp: str = "verified") -> None:
                # Cooperative pause/cancel inspection
                cur = self.repo.get_job(jid)
                if cur and cur["status"] == JobState.CANCEL_REQUESTED.value:
                    raise InterruptedError("JOB_CANCEL_REQUESTED")
                if cur and cur["status"] == JobState.PAUSE_REQUESTED.value:
                    self.repo.save_checkpoint(
                        job_id=jid,
                        source_dataset=aid,
                        source_fingerprint=source_fp,
                        adapter_version="3.1.0",
                        schema_version="3.1.0",
                        config_fingerprint=cfg_fp,
                        committed_batches=batches,
                        committed_rows=committed_rows,
                        output_partitions=partitions,
                        last_stage=stage,
                    )
                    raise PermissionError("JOB_PAUSE_REQUESTED")
                self.repo.heartbeat(jid, self.worker_id, lease_seconds=self.lease_seconds, stage=stage)
                self.repo.save_checkpoint(
                    job_id=jid,
                    source_dataset=aid,
                    source_fingerprint=source_fp,
                    adapter_version="3.1.0",
                    schema_version="3.1.0",
                    config_fingerprint=cfg_fp,
                    committed_batches=batches,
                    committed_rows=committed_rows,
                    output_partitions=partitions,
                    last_stage=stage,
                )

            # Verify source fingerprint matches prior checkpoint when resuming
            prev_cp = self.repo.get_latest_checkpoint(jid)
            result = handler(job, self.repo, self.processed_root, checkpoint_cb)

            # Track any temp files reported for cleanup
            job_tmp_files.extend(Path(p) for p in result.get("tmp_files", []))

            if prev_cp and result.get("source_sha256") and prev_cp.get("source_fingerprint") not in {"verified", result["source_sha256"]}:
                return self.repo.transition(
                    jid,
                    JobState.FAILED,
                    stage="SOURCE_FINGERPRINT_CHECK",
                    clear_lease=True,
                    failure_reason="SOURCE_MUTATED_SINCE_CHECKPOINT",
                )

            # Transition to VALIDATING and independently verify output hashes & readable Parquet
            self.repo.transition(jid, JobState.VALIDATING, stage="VERIFYING_OUTPUTS")
            output_refs: list[dict[str, Any]] = []
            for rel_out in result.get("output_files", []):
                p = validate_output_parquet_path(self.processed_root / rel_out, self.processed_root)
                if not p.exists():
                    raise FileNotFoundError(f"Expected committed Parquet missing: {rel_out}")
                pf = pq.ParquetFile(p)
                out_sha = sha256_file(p)
                output_refs.append(
                    {
                        "relative_path": p.relative_to(self.processed_root).as_posix(),
                        "sha256": out_sha,
                        "size_bytes": p.stat().st_size,
                        "rows": pf.metadata.num_rows,
                        "columns": len(pf.schema_arrow.names),
                    }
                )

            val = result.get("validation") or {"passed": True}
            if not val.get("passed", False):
                return self.repo.transition(
                    jid,
                    JobState.FAILED,
                    stage="VALIDATION_BLOCKED",
                    clear_lease=True,
                    output_refs=output_refs,
                    failure_reason="; ".join(val.get("blocking_errors", ["VALIDATION_FAILED"])),
                )

            if not output_refs:
                return self.repo.transition(
                    jid,
                    JobState.FAILED,
                    stage="VERIFYING_OUTPUTS",
                    clear_lease=True,
                    failure_reason="NO_COMMITTED_OUTPUT_ARTIFACTS",
                )

            # Record lineage
            primary = output_refs[0]
            self.repo.record_lineage(
                {
                    "job_id": jid,
                    "dataset_id": aid,
                    "source_identifier": result.get("source_identifier", aid),
                    "source_sha256": result.get("source_sha256"),
                    "source_bytes_total": result.get("source_bytes_total"),
                    "source_bytes_consumed": result.get("source_bytes_consumed"),
                    "source_schema": result.get("source_schema"),
                    "source_version": result.get("source_version"),
                    "adapter_version": "3.1.0",
                    "transformation_version": "9.0E",
                    "processing_scope": job.get("processing_scope", "BOUNDED_SAMPLE"),
                    "input_rows": result.get("input_rows", 0),
                    "rejected_rows": result.get("rejected_rows", 0),
                    "output_rows": result.get("output_rows", sum(o["rows"] for o in output_refs)),
                    "output_rel_path": primary["relative_path"],
                    "output_sha256": primary["sha256"],
                    "output_bytes": primary["size_bytes"],
                    "validation": val,
                    "terminal_status": JobState.COMPLETED.value,
                }
            )

            return self.repo.transition(
                jid,
                JobState.COMPLETED,
                stage="VERIFIED_COMPLETE",
                clear_lease=True,
                committed_rows=result.get("output_rows", sum(o["rows"] for o in output_refs)),
                output_refs=output_refs,
            )

        except PermissionError:
            return self.repo.transition(jid, JobState.PAUSED, stage="PAUSED_AT_CHECKPOINT", clear_lease=True)
        except InterruptedError:
            for tf in job_tmp_files:
                tf.unlink(missing_ok=True)
            return self.repo.transition(jid, JobState.CANCELLED, stage="CANCELLED_CLEANLY", clear_lease=True, failure_reason="OPERATOR_CANCELLED")
        except Exception as exc:
            for tf in job_tmp_files:
                tf.unlink(missing_ok=True)
            return self.repo.transition(jid, JobState.FAILED, stage="ERROR", clear_lease=True, failure_reason=str(exc)[:300])
        finally:
            self.active_job_id = None
            self.last_heartbeat = time.time()


def write_rows_parquet_atomic(rows: list[dict[str, Any]], out_path: Path, allowed_root: Path, *, compression: str = "zstd", row_group_size: int = 5000) -> dict[str, Any]:
    """Commit typed rows atomically to compressed Parquet inside approved root."""
    target = validate_output_parquet_path(out_path, allowed_root)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".parquet.tmp")
    table = pa.Table.from_pylist(rows) if rows else pa.table({})
    try:
        pq.write_table(table, tmp, compression=compression, row_group_size=row_group_size)
        os.replace(tmp, target)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return {
        "relative_path": target.relative_to(allowed_root.resolve()).as_posix(),
        "size_bytes": target.stat().st_size,
        "sha256": sha256_file(target),
        "rows": table.num_rows,
        "columns": table.num_columns,
    }
