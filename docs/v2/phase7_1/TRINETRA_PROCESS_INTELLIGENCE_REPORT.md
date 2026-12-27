# TRINETRA Phase 7.1 — Process Intelligence Report
- **Read-Only Metadata Collected:** `PID`, `PPID`, `name`, `status`, `create_time`, `num_threads`, `cpu_percent`, `memory_mb`, `connection_count`.
- **Privacy Guarantee:** Zero command-line arguments, environment variables, process memory, or credentials collected; zero Kill/Suspend controls exposed.
- **Process Tree & Delta:** `get_process_tree()` reconstructs parent-child hierarchies and tracks `new` and `exited` PIDs across snapshots.
- **Measured Cold Pass Latency:** `8,910.22 ms` (`psutil.process_iter`).
