"""TRINETRA v3.0 runtime & bounded background job manager (Phase 9.0B).

Lazy-initialized: importing this module starts NO threads and performs NO scans.
"""

from __future__ import annotations

import threading
import time
import uuid
from typing import Any, Callable

from shield_rca.v3.core.capabilities import build_capability_registry
from shield_rca.v3.core.config import V3Config, load_v3_config
from shield_rca.v3.core.exceptions import V3JobError, V3JobNotFoundError, V3ResourceGuardError
from shield_rca.v3.core.feature_flags import get_feature_flags
from shield_rca.v3.core.health import build_foundation_health
from shield_rca.v3.core.logging_config import V3EventLogger
from shield_rca.v3.core.paths import V3PathManager
from shield_rca.v3.core.resources import V3ResourceManager
from shield_rca.v3.datasets.integrity import verify_single_file
from shield_rca.v3.datasets.registry import V3DatasetRegistryService
from shield_rca.v3.governance.safety_bridge import V3SafetyBridge
from shield_rca.v3.infrastructure.storage_interfaces import get_storage_adapter_statuses


class V3Runtime:
    """Thread-safe coordinator for V3 foundation services and bounded jobs."""

    def __init__(self, config: V3Config | None = None):
        self.config = config or load_v3_config()
        self.paths = V3PathManager(self.config)
        self.resources = V3ResourceManager(self.config)
        self.registry = V3DatasetRegistryService(self.config)
        self.safety = V3SafetyBridge(self.config)
        self.events = V3EventLogger()

        self._job_lock = threading.Lock()
        self._jobs: dict[str, dict[str, Any]] = {}
        self._cancel_flags: dict[str, threading.Event] = {}
        self.resources.bind_job_counters(self.active_job_count, lambda: 0)

    def active_job_count(self) -> int:
        with self._job_lock:
            return sum(1 for j in self._jobs.values() if j["status"] in {"PENDING", "RUNNING"})

    def list_jobs(self) -> list[dict[str, Any]]:
        with self._job_lock:
            return [dict(j) for j in sorted(self._jobs.values(), key=lambda x: x["created_at"], reverse=True)]

    def get_job(self, job_id: str) -> dict[str, Any]:
        with self._job_lock:
            if job_id not in self._jobs:
                raise V3JobNotFoundError(f"Job not found: {job_id}")
            return dict(self._jobs[job_id])

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        with self._job_lock:
            if job_id not in self._jobs:
                raise V3JobNotFoundError(f"Job not found: {job_id}")
            ev = self._cancel_flags.get(job_id)
            if ev:
                ev.set()
            job = self._jobs[job_id]
            if job["status"] in {"PENDING", "RUNNING"}:
                job["status"] = "CANCELLING"
            return dict(job)

    def _start_bounded_job(self, job_type: str, target_fn: Callable[[threading.Event, dict[str, Any]], None]) -> dict[str, Any]:
        with self._job_lock:
            for existing in self._jobs.values():
                if existing["job_type"] == job_type and existing["status"] in {"PENDING", "RUNNING", "CANCELLING"}:
                    raise V3JobError(f"A {job_type} job is already active ({existing['job_id']}).")
            active = sum(1 for j in self._jobs.values() if j["status"] in {"PENDING", "RUNNING"})
            if active >= self.config.max_concurrent_jobs:
                raise V3JobError(f"Max concurrent V3 jobs ({self.config.max_concurrent_jobs}) reached.")

            job_id = f"v3job_{uuid.uuid4().hex[:10]}"
            ev = threading.Event()
            job = {
                "job_id": job_id,
                "job_type": job_type,
                "status": "RUNNING",
                "progress_current": 0,
                "progress_total": 0,
                "result": None,
                "error": None,
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "finished_at": None,
            }
            self._jobs[job_id] = job
            self._cancel_flags[job_id] = ev
            # Bound retained terminal job history to avoid unbounded memory growth
            terminal = [
                (k, v["created_at"])
                for k, v in self._jobs.items()
                if v["status"] in {"COMPLETED", "FAILED", "CANCELLED"}
            ]
            if len(terminal) > 100:
                terminal.sort(key=lambda x: x[1])
                for old_id, _ in terminal[: len(terminal) - 100]:
                    self._jobs.pop(old_id, None)
                    self._cancel_flags.pop(old_id, None)

        def _runner() -> None:
            t0 = time.monotonic()
            try:
                target_fn(ev, job)
                if ev.is_set():
                    job["status"] = "CANCELLED"
                elif job["status"] == "RUNNING":
                    job["status"] = "COMPLETED"
            except InterruptedError:
                job["status"] = "CANCELLED"
            except Exception as exc:
                job["status"] = "FAILED"
                job["error"] = str(exc)[:300]
            finally:
                job["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                self.events.emit(
                    severity="INFO" if job["status"] == "COMPLETED" else "WARNING",
                    component="v3.runtime",
                    event_type=f"job_{job_type}",
                    status=job["status"],
                    job_id=job_id,
                    duration_ms=(time.monotonic() - t0) * 1000,
                )

        th = threading.Thread(target=_runner, name=f"trinetra-{job_id}", daemon=True)
        th.start()
        return dict(job)

    def start_dataset_refresh_job(self) -> dict[str, Any]:
        dec = self.resources.evaluate_profile("DATASET_DISCOVERY")
        if dec["decision"].startswith("BLOCKED_"):
            raise V3ResourceGuardError(dec["reason"], detail=dec)

        def _work(ev: threading.Event, job: dict[str, Any]) -> None:
            job["progress_total"] = 1
            summary = self.registry.get_summary(force_refresh=True)
            job["progress_current"] = 1
            job["result"] = summary

        return self._start_bounded_job("dataset_refresh", _work)

    def start_bounded_verify_job(self, *, max_files: int = 10) -> dict[str, Any]:
        dec = self.resources.evaluate_profile("ARCHIVE_VERIFICATION")
        if dec["decision"].startswith("BLOCKED_"):
            raise V3ResourceGuardError(dec["reason"], detail=dec)
        if not self.config.dataset_root or not self.config.dataset_root.exists():
            raise V3ResourceGuardError("Dataset root is not configured or does not exist.")

        max_files = max(1, min(int(max_files), 50))

        def _work(ev: threading.Event, job: dict[str, Any]) -> None:
            candidates = []
            for rec in self.registry.load():
                rel = rec.get("relative_path") or ""
                if rec["availability_status"] in {"VERIFIED", "PARTIALLY_VERIFIED", "UNCONFIRMED_DOWNLOAD"} and rel:
                    p = self.config.dataset_root / rel
                    if p.is_file() and p.stat().st_size <= 25 * 1024 * 1024:
                        candidates.append((rel, p, rec.get("checksum_sha256")))
                if len(candidates) >= max_files:
                    break
            job["progress_total"] = len(candidates)
            results = []
            for rel, p, expected in candidates:
                if ev.is_set():
                    raise InterruptedError()
                results.append(verify_single_file(p, rel, expected_sha256=expected, cancel_check=ev.is_set))
                job["progress_current"] += 1
            job["result"] = {"checked": len(results), "items": results}

        return self._start_bounded_job("dataset_verify", _work)

    def get_capabilities(self) -> list[dict[str, Any]]:
        snap = self.resources.get_snapshot()
        return build_capability_registry(
            dataset_root_available=bool(self.config.dataset_root and self.config.dataset_root.exists()),
            gpu_available=bool((snap.get("gpu") or {}).get("available")),
            system_free_gb=snap.get("system_drive_free_gb"),
            virtualization_enabled=snap.get("virtualization_enabled"),
        )

    def get_health(self) -> dict[str, Any]:
        snap = self.resources.get_snapshot()
        ds_sum = self.registry.get_summary()
        caps = self.get_capabilities()
        return build_foundation_health(
            config=self.config,
            resource_snapshot=snap,
            dataset_summary=ds_sum,
            capabilities=caps,
            active_jobs=self.active_job_count(),
        )

    def get_storage_overview(self) -> dict[str, Any]:
        return {
            "locations": self.paths.storage_report(),
            "adapters": get_storage_adapter_statuses(),
        }

    def get_feature_flags(self) -> list[dict[str, Any]]:
        return [f.to_dict() for f in get_feature_flags(self.config)]

    def shutdown(self) -> None:
        with self._job_lock:
            for ev in self._cancel_flags.values():
                ev.set()


_runtime_lock = threading.Lock()
_runtime_instance: V3Runtime | None = None


def get_v3_runtime() -> V3Runtime:
    global _runtime_instance
    with _runtime_lock:
        if _runtime_instance is None:
            _runtime_instance = V3Runtime()
        return _runtime_instance


def reset_v3_runtime_for_tests(config: V3Config | None = None) -> V3Runtime:
    global _runtime_instance
    with _runtime_lock:
        if _runtime_instance is not None:
            _runtime_instance.shutdown()
        _runtime_instance = V3Runtime(config=config)
        return _runtime_instance
