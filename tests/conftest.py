"""Session-wide pytest isolation configuration for TRINETRA.

Ensures every automated test run uses ephemeral temporary databases, ledgers,
RLM JSONL logs, traces, threat-intel stores, shadow telemetry logs, pipeline
checkpoints, and operator token files — never touching live operational artifacts
under ``artifacts/incidents/cyberheal.db`` or repository root state files.
"""

from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
_LIVE_DB_PATH = (_REPO_ROOT / "artifacts" / "incidents" / "cyberheal.db").resolve()
_PYTEST_TEMP_DIR: Path | None = None


def pytest_configure(config) -> None:
    """Configure isolated temporary runtime paths before test collection/imports."""
    global _PYTEST_TEMP_DIR
    tmp_dir = Path(tempfile.mkdtemp(prefix="trinetra_pytest_")).resolve()
    _PYTEST_TEMP_DIR = tmp_dir

    isolated_env = {
        "TRINETRA_DB_PATH": str(tmp_dir / "cyberheal_test.db"),
        "TRINETRA_INCIDENT_STORE_JSON": str(tmp_dir / "approvals_test.json"),
        "TRINETRA_LEDGER_PATH": str(tmp_dir / "blockchain_test.json"),
        "TRINETRA_RLM_PATH": str(tmp_dir / "learning_records.jsonl"),
        "TRINETRA_PIPELINE_STATE_PATH": str(tmp_dir / "pipeline_state.json"),
        "TRINETRA_TRACE_DIR": str(tmp_dir / "traces"),
        "TRINETRA_ASSET_STORE_PATH": str(tmp_dir / "asset_registry.json"),
        "TRINETRA_IOC_STORE_PATH": str(tmp_dir / "local_ioc_feed.json"),
        "TRINETRA_SHADOW_LOG_PATH": str(tmp_dir / "shadow_telemetry.jsonl"),
        "TRINETRA_OPERATOR_TOKEN_PATH": str(tmp_dir / ".trinetra_operator_token"),
        "SAFE_MODE": "true",
        "TRINETRA_OFFLINE_ONLY": "true",
    }

    for key, value in isolated_env.items():
        os.environ[key] = value

    resolved_db = Path(os.environ["TRINETRA_DB_PATH"]).resolve()
    if resolved_db == _LIVE_DB_PATH:
        raise RuntimeError(
            f"Refusing to run pytest against live operational database: {resolved_db}"
        )


def pytest_unconfigure(config) -> None:
    """Clean up ephemeral pytest temporary directory at session shutdown."""
    global _PYTEST_TEMP_DIR
    if _PYTEST_TEMP_DIR and _PYTEST_TEMP_DIR.exists():
        shutil.rmtree(_PYTEST_TEMP_DIR, ignore_errors=True)
        _PYTEST_TEMP_DIR = None
