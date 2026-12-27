"""Protected Artifact Write Guard for Test & Isolated Execution Modes (Phase 7.5.1).

Prevents tests, benchmarks, and Playwright harnesses from resolving writable targets
onto protected ML checkpoints, scalers, operational cyberheal.db, or operator token files.
Uses Path.resolve() so relative paths, symlinks, and case differences are normalized.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[3]

PROTECTED_RELATIVE_PATHS: tuple[str, ...] = (
    "artifacts/world_model/best_model.pt",
    "artifacts/world_model/state_scaler.joblib",
    "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt",
    "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/state_scaler.joblib",
    "artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt",
    "artifacts/world_model/candidates/candidate_d/D2_cse_cicids2018/checkpoint_best.pt",
    "artifacts/world_model/candidates/candidate_d/D3_joint_domain_a/checkpoint_best.pt",
    "artifacts/world_model/candidates/candidate_d/D4_ctu13_domain_b/checkpoint_best.pt",
    "artifacts/incidents/cyberheal.db",
    "artifacts/runtime_logs/.trinetra_operator_token",
)


def _norm(p: Path) -> str:
    return os.path.normcase(str(p.resolve()))


def get_protected_resolved_paths(root: Path | None = None) -> set[str]:
    base = (root or PROJECT_ROOT).resolve()
    return {_norm(base / rel) for rel in PROTECTED_RELATIVE_PATHS}


def is_protected_artifact_path(candidate: str | Path, root: Path | None = None) -> bool:
    return _norm(Path(candidate)) in get_protected_resolved_paths(root=root)


def assert_not_protected_test_target(candidate: str | Path, *, purpose: str = "test write", root: Path | None = None) -> Path:
    resolved = Path(candidate).resolve()
    if is_protected_artifact_path(resolved, root=root):
        raise PermissionError(
            f"Refusing {purpose} against protected TRINETRA artifact: {resolved}. "
            "Configure an isolated temporary path (e.g. under D:\\TRINETRA\\tmp\\)."
        )
    return resolved


def build_isolated_test_env(base_dir: str | Path) -> dict[str, str]:
    """Return a complete subprocess-inheritable environment isolating every TRINETRA store."""
    iso = Path(base_dir).resolve()
    iso.mkdir(parents=True, exist_ok=True)
    return {
        "TRINETRA_DB_PATH": str(iso / "cyberheal.db"),
        "TRINETRA_ENDPOINT_DB_PATH": str(iso / "endpoint.db"),
        "TRINETRA_MALWARE_DB_PATH": str(iso / "malware.db"),
        "TRINETRA_FIREWALL_DB_PATH": str(iso / "firewall.db"),
        "TRINETRA_CODESEC_DB_PATH": str(iso / "code_security.db"),
        "TRINETRA_RECOVERY_DB_PATH": str(iso / "system_recovery.db"),
        "TRINETRA_INCIDENT_STORE_JSON": str(iso / "incidents.json"),
        "TRINETRA_RLM_PATH": str(iso / "rlm.json"),
        "TRINETRA_EXPERIENCE_STORE_PATH": str(iso / "experience.json"),
        "TRINETRA_RECOMMENDATION_REGISTRY_PATH": str(iso / "recommendations.json"),
        "TRINETRA_SHADOW_DB_PATH": str(iso / "shadow.db"),
        "TRINETRA_OPERATOR_TOKEN_PATH": str(iso / ".trinetra_operator_token"),
        "SAFE_MODE": "true",
        "CYBERHEAL_SAFE_MODE": "true",
    }
