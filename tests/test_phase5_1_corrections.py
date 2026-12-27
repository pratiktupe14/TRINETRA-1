"""Phase 5.1 regression tests verifying audit corrections, DB isolation, auth accuracy,
280-D schema/scaler disclosures, and portable dataset configuration."""

from __future__ import annotations

import os
from pathlib import Path

import joblib
import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.security import (
    get_or_create_local_operator_token,
    is_sensitive_mutation_request,
)
from api.tracing import OmiumTracer
from shield_rca.config_paths import (
    get_allowed_netflow_roots,
    get_cicids2017_archive_path,
    get_cicids2018_benign_csv,
    get_cicids2018_dir,
    get_ctu13_dir,
    get_ctu13_zip_path,
    get_external_data_dir,
)
from shield_rca.cyberheal_db import CyberHealDatabase
from shield_rca.incident_approval_store import incident_approval_store
from shield_rca.network_state.state_encoder import NetworkStateEncoder
from shield_rca.network_state.state_schema import (
    GROUP_CONTINUOUS,
    GROUP_ENDPOINT_DERIVED,
    GROUP_MACRO_INDICATORS,
    GROUP_SHAPE,
    GROUP_TCP_FLAGS,
    STATE_FEATURE_DIM,
    _build_state_feature_names,
)
from shield_rca.rlm_feedback import RLMStore
from shield_rca.threat_intel.asset_store import AssetContextStore
from shield_rca.threat_intel.ioc_store import ThreatIntelStore
from shield_rca.world_model.shadow_wrapper import (
    OptimizedShadowWorldModelWrapper,
    ShadowConfig,
    ShadowWorldModelWrapper,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
LIVE_DB_PATH = (REPO_ROOT / "artifacts" / "incidents" / "cyberheal.db").resolve()


def test_pytest_db_and_runtime_paths_are_isolated() -> None:
    """Ensure automated pytest never targets live cyberheal.db or live runtime state files."""
    env_db = os.getenv("TRINETRA_DB_PATH", "")
    assert env_db, "TRINETRA_DB_PATH must be set by tests/conftest.py"
    assert Path(env_db).resolve() != LIVE_DB_PATH
    assert incident_approval_store.db.db_path.resolve() != LIVE_DB_PATH

    db = CyberHealDatabase()
    assert db.db_path.resolve() == Path(env_db).resolve()
    assert db.db_path.resolve() != LIVE_DB_PATH

    rlm = RLMStore()
    assert rlm.storage_path.resolve() == Path(os.environ["TRINETRA_RLM_PATH"]).resolve()

    tracer = OmiumTracer()
    assert tracer.trace_dir.resolve() == Path(os.environ["TRINETRA_TRACE_DIR"]).resolve()

    assets = AssetContextStore()
    assert assets.persistence_path.resolve() == Path(os.environ["TRINETRA_ASSET_STORE_PATH"]).resolve()

    iocs = ThreatIntelStore()
    assert iocs.persistence_path.resolve() == Path(os.environ["TRINETRA_IOC_STORE_PATH"]).resolve()


def test_health_probe_clarifies_optional_global_vs_mandatory_sensitive_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GET /health accurately reports optional TRINETRA_LOCAL_AUTH_TOKEN vs mandatory sensitive auth."""
    client = TestClient(app)

    monkeypatch.delenv("TRINETRA_LOCAL_AUTH_TOKEN", raising=False)
    res_unset = client.get("/health")
    assert res_unset.status_code == 200
    body_unset = res_unset.json()
    assert body_unset["status"] == "ok"
    assert body_unset["safe_mode"] is True
    assert body_unset["offline_only"] is True
    assert body_unset["auth_token_enabled"] is False
    assert body_unset["global_mutation_token_env_set"] is False
    assert body_unset["sensitive_auth_enforced"] is True
    assert body_unset["sensitive_auth_mode"] == "mandatory_local_operator_token"
    assert "auth_scope_summary" in body_unset

    monkeypatch.setenv("TRINETRA_LOCAL_AUTH_TOKEN", "phase5-1-test-token-value-12345")
    res_set = client.get("/health")
    assert res_set.status_code == 200
    body_set = res_set.json()
    assert body_set["auth_token_enabled"] is True
    assert body_set["global_mutation_token_env_set"] is True
    assert body_set["sensitive_auth_enforced"] is True


def test_all_sensitive_mutations_enforce_401_without_operator_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """All 24 sensitive routes (14 core + 6 shadow + 2 live + 1 revoke + 1 recommendation decide) enforce 401 without token."""
    monkeypatch.delenv("TRINETRA_LOCAL_AUTH_TOKEN", raising=False)
    client = TestClient(app)

    def _iter_routes(routes):
        for route in routes:
            if hasattr(route, "original_router") and hasattr(route.original_router, "routes"):
                yield from _iter_routes(route.original_router.routes)
            else:
                yield route

    sensitive_targets: list[tuple[str, str]] = []
    for route in _iter_routes(app.routes):
        methods = getattr(route, "methods", None) or set()
        path = getattr(route, "path", "")
        if not path:
            continue
        for method in sorted(methods - {"HEAD", "OPTIONS"}):
            if is_sensitive_mutation_request(method, path):
                sensitive_targets.append((method, path))

    assert len(sensitive_targets) == 24, f"Expected 24 sensitive mutation routes, got {sensitive_targets}"

    for method, raw_path in sensitive_targets:
        concrete_path = (
            raw_path.replace("{incident_id}", "INC-AUTH-TEST")
            .replace("{approval_id}", "APP-AUTH-TEST")
            .replace("{record_id}", "REC-AUTH-TEST")
            .replace("{recommendation_id}", "RCM-AUTH-TEST")
        )
        resp = client.request(method, concrete_path, json={})
        assert resp.status_code == 401, f"{method} {raw_path} returned {resp.status_code} instead of 401"

    bad_verify = client.post("/api/v1/auth/operator-verify", json={})
    assert bad_verify.status_code == 401

    token = get_or_create_local_operator_token()
    ok_verify = client.post(
        "/api/v1/auth/operator-verify",
        headers={"X-TRINETRA-Token": token},
    )
    assert ok_verify.status_code == 200
    assert ok_verify.json()["authenticated"] is True


def test_280d_schema_is_five_groups_and_scalers_are_standard_scaler() -> None:
    """Verify exact 280-D composition (150+48+66+6+10) and StandardScaler classes."""
    assert len(GROUP_CONTINUOUS) * 5 == 150
    assert len(GROUP_TCP_FLAGS) * 4 == 48
    assert len(GROUP_SHAPE) * 2 == 66
    assert len(GROUP_ENDPOINT_DERIVED) == 6
    assert len(GROUP_MACRO_INDICATORS) == 10
    from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES

    assert 150 + 48 + 66 + 6 + 10 == STATE_FEATURE_DIM == 280
    assert len(_build_state_feature_names()) == 280
    assert len(STATE_FEATURE_NAMES) == 280
    _ = NetworkStateEncoder()

    prod_scaler_path = REPO_ROOT / "artifacts" / "world_model" / "state_scaler.joblib"
    cand_c_scaler_path = (
        REPO_ROOT
        / "artifacts"
        / "world_model"
        / "candidates"
        / "cic_ids2017"
        / "phase2_3_temporal_residual_corrected"
        / "state_scaler.joblib"
    )
    assert prod_scaler_path.is_file()
    assert cand_c_scaler_path.is_file()
    assert type(joblib.load(prod_scaler_path)).__name__ == "StandardScaler"
    assert type(joblib.load(cand_c_scaler_path)).__name__ == "StandardScaler"


def test_portable_dataset_paths_support_environment_overrides(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Verify dataset/archive resolvers accept portable environment overrides cleanly."""
    ext_dir = tmp_path / "ext_datasets"
    ext_dir.mkdir()
    monkeypatch.setenv("TRINETRA_EXTERNAL_DATA_DIR", str(ext_dir))
    assert get_external_data_dir() == ext_dir
    assert get_cicids2017_archive_path() == ext_dir / "archive.zip"
    assert get_ctu13_zip_path() == ext_dir / "CTU13.zip"

    custom_zip = tmp_path / "custom_cic17.zip"
    custom_ctu_dir = tmp_path / "ctu13_extracted"
    custom_cse_dir = tmp_path / "cse2018_csv"
    monkeypatch.setenv("TRINETRA_CICIDS2017_ZIP", str(custom_zip))
    monkeypatch.setenv("TRINETRA_CTU13_DIR", str(custom_ctu_dir))
    monkeypatch.setenv("TRINETRA_CICIDS2018_DIR", str(custom_cse_dir))

    assert get_cicids2017_archive_path() == custom_zip
    assert get_ctu13_dir() == custom_ctu_dir
    assert get_cicids2018_dir() == custom_cse_dir
    assert get_cicids2018_benign_csv().parent == custom_cse_dir
    roots = get_allowed_netflow_roots(REPO_ROOT)
    assert ext_dir.resolve() in roots
    assert custom_ctu_dir.resolve() in roots


def test_shadow_log_flush_respects_isolation_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify ShadowWorldModelWrapper & OptimizedShadowWorldModelWrapper write to isolated env path."""
    target = tmp_path / "shadow_isolated.jsonl"
    monkeypatch.setenv("TRINETRA_SHADOW_LOG_PATH", str(target))

    base_wrapper = object.__new__(ShadowWorldModelWrapper)
    base_wrapper.config = ShadowConfig(enabled=False)
    base_wrapper._write_shadow_log({"step": 1, "mode": "base"})

    opt_wrapper = object.__new__(OptimizedShadowWorldModelWrapper)
    opt_wrapper.config = ShadowConfig(enabled=False)
    opt_wrapper._telemetry_buffer = [{"step": 2, "mode": "buffered"}]
    opt_wrapper.flush_shadow_logs()

    assert target.is_file()
    content = target.read_text(encoding="utf-8")
    assert '"mode": "base"' in content
    assert '"mode": "buffered"' in content
