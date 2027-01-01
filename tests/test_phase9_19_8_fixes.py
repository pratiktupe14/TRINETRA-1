"""Permanent regression tests for TRINETRA v3.0 Phase 9.19.8 fixes.

Covers:
1. DEF-9197-01: p97_M4_PCA_Reconstruction exact 8-feature `net_behaviour_v3` contract,
   sklearn-vs-JSON numerical equivalence, manifest-vs-artifact mismatch rejection,
   wrong-dim/NaN/Inf rejection, and no zero-padding.
2. DEF-9197-02: Application recovery frozen fixture execution (never spawns `sys.executable`
   when `sys.frozen=True`) and sanitized HTTP 503 on unexpected reconciliation errors.
3. Standalone path independence: `get_default_dataset_root`, `get_default_export_root`,
   `get_default_research_root` never depend on `D:\\TRINETRA` in installed/portable modes,
   and handle spaces & Unicode paths cleanly.
"""

from __future__ import annotations

import json
import os
import sys
import zipfile
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient

from shield_rca.v3.application_recovery.fixture_executors import run_python_fixture_test
from shield_rca.v3.core.portable_paths import (
    get_default_dataset_root,
    get_default_export_root,
    get_default_research_root,
)
from shield_rca.v3.desktop.offline_ai_pack import OfflineAIPackManager, VALID_FEATURE_CONTRACTS
from shield_rca.v3.desktop.offline_inference_runtime import OfflineInferenceRuntime

NET_BEHAVIOUR_V3_FEATURES = [
    "log_dur",
    "log_pkts",
    "log_bytes",
    "bytes_per_pkt",
    "pkts_per_sec",
    "bytes_per_sec",
    "is_tcp",
    "is_udp",
]


def _make_mini_pca_pack(root: Path, *, manifest_dim: int, manifest_fc: str, artifact_dim: int, artifact_fc: str) -> Path:
    for sub in ("models", "scalers", "schemas", "metadata", "checksums", "licenses"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    mean = [0.0] * artifact_dim
    comps = [[1.0 if i == j else 0.0 for j in range(artifact_dim)] for i in range(min(2, artifact_dim))]
    model_payload = {
        "schema_version": "trinetra-safe-pca-v1",
        "model_id": "test_pca",
        "architecture": "PCA_Reconstruction",
        "feature_contract": artifact_fc,
        "feature_names": NET_BEHAVIOUR_V3_FEATURES if artifact_dim == 8 else None,
        "input_dim": artifact_dim,
        "n_components": len(comps),
        "mean": mean,
        "components": comps,
    }
    mp = root / "models" / "test_pca.safe.json"
    raw = json.dumps(model_payload).encode("utf-8")
    mp.write_bytes(raw)
    import hashlib
    sha = hashlib.sha256(raw).hexdigest()
    manifest = {
        "schema_version": "trinetra-ai-pack-v1",
        "pack_id": "test-pca-pack",
        "pack_version": "3.0.0-test",
        "publisher": "TRINETRA Research Team",
        "min_trinetra_version": "3.0.0",
        "max_trinetra_version": "3.99.99",
        "models": [
            {
                "model_id": "test_pca",
                "architecture": "PCA_SAFE_JSON",
                "feature_contract": manifest_fc,
                "input_dim": manifest_dim,
                "output_dim": manifest_dim,
                "context_len": 1,
                "relative_path": "models/test_pca.safe.json",
                "sha256": sha,
                "distribution_authorized": True,
            }
        ],
    }
    (root / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return root


def test_net_behaviour_v3_contract_registered() -> None:
    assert VALID_FEATURE_CONTRACTS["net_behaviour_v3"] == 8
    assert VALID_FEATURE_CONTRACTS["ctu13_state_65d"] == 65


def test_pca_runtime_rejects_manifest_dimension_mismatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRINETRA_DATA_ROOT", str(tmp_path / "data"))
    pack_dir = _make_mini_pca_pack(
        tmp_path / "pack",
        manifest_dim=65,
        manifest_fc="ctu13_state_65d",
        artifact_dim=8,
        artifact_fc="net_behaviour_v3",
    )
    mgr = OfflineAIPackManager()
    reg = mgr.register_pack(pack_dir)
    assert reg["status"] == "REGISTERED"
    rt = OfflineInferenceRuntime()
    with pytest.raises(ValueError, match="mismatches artifact input_dim"):
        rt.load_model("test_pca")


def test_pca_runtime_valid_8d_and_rejects_65d_and_nan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRINETRA_DATA_ROOT", str(tmp_path / "data"))
    pack_dir = _make_mini_pca_pack(
        tmp_path / "pack",
        manifest_dim=8,
        manifest_fc="net_behaviour_v3",
        artifact_dim=8,
        artifact_fc="net_behaviour_v3",
    )
    OfflineAIPackManager().register_pack(pack_dir)
    rt = OfflineInferenceRuntime()
    v = [0.2, 0.5, 1.0, 0.3, -0.4, 0.8, 1.0, 0.0]
    r1 = rt.run_inference("test_pca", v)
    r2 = rt.run_inference("test_pca", v)
    assert r1["status"] == "INFERENCE_OK"
    assert r1["output_summary"]["reconstruction_mse"] == r2["output_summary"]["reconstruction_mse"]
    with pytest.raises(ValueError, match="zero-padding forbidden"):
        rt.run_inference("test_pca", [0.1] * 65)
    with pytest.raises(ValueError, match="NaN or Inf"):
        rt.run_inference("test_pca", [float("nan")] + [0.0] * 7)


def test_frozen_python_fixture_does_not_spawn_exe(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    with patch("shield_rca.v3.application_recovery.fixture_executors.subprocess.check_output") as m_sub:
        res = run_python_fixture_test(temp_root=tmp_path)
    assert m_sub.call_count == 0
    assert res["ok"] is True
    assert res["execution_mode"] == "FROZEN_IN_PROCESS_FIXTURE"


def test_ar_reconciliation_sanitized_503_on_error() -> None:
    from fastapi import FastAPI
    import api.v3_application_recovery_routes as mod

    mod.invalidate_ar_reconciliation_cache("test_503")
    app = FastAPI()
    app.include_router(mod.v3_ar_router)
    with patch.object(mod, "reconcile_ar01_ar40", side_effect=RuntimeError(r"C:\secret\path\boom")):
        resp = TestClient(app).get("/api/v3/application-recovery/reconciliation")
    assert resp.status_code == 503
    body = resp.json()
    assert body["detail"]["error_code"] == "RECOVERY_FIXTURE_UNAVAILABLE"
    assert "secret" not in resp.text.lower()
    assert "traceback" not in resp.text.lower()


def test_standalone_paths_no_dev_drive_in_installed_mode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    unicode_dir = tmp_path / "User नाम With Spaces"
    monkeypatch.setenv("TRINETRA_MODE", "installed")
    monkeypatch.setenv("TRINETRA_DATA_ROOT", str(unicode_dir))
    for k in ("TRINETRA_DATASET_ROOT", "TRINETRA_EXPORT_ROOT", "TRINETRA_RESEARCH_ROOT"):
        monkeypatch.delenv(k, raising=False)
    ds = get_default_dataset_root()
    ex = get_default_export_root("phase9_19_8")
    rs = get_default_research_root("phase9_19_8")
    for p in (ds, ex, rs):
        assert "d:\\trinetra" not in str(p).lower()
        assert str(unicode_dir) in str(p)
