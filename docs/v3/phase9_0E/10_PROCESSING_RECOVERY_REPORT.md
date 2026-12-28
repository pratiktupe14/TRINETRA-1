# 10 — Processing Recovery Report

- **Experiment I (Stale Worker Lease Recovery):** Simulated expired lease (`lease_seconds=0.01`); `recover_stale_jobs()` detected expired lease, cleared dead worker ownership, re-queued job (`RECOVERED_REQUEUED`, `attempts < max_attempts`), and live worker completed job cleanly (`COMPLETED`).
- **Max Retry Guard:** After `attempts >= max_attempts` (`3`), stale jobs transition to terminal `FAILED` (`STALE_WORKER_MAX_ATTEMPTS`).
- **Windows File Lock Fix:** Explicitly closed all `sqlite3.connect` handles in `job_repository.py` (`try/finally: con.close()`) after discovering Python's context manager commits without closing handles on Windows.

See diagram: [24_resource_aware_processing_recovery.svg](../diagrams/24_resource_aware_processing_recovery.svg).
