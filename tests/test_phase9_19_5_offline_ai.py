"""Phase 9.19.5 — Offline AI Inference Runtime, Safe ZIP Install, Stale Lock & BLK-05 Tests."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

from shield_rca.v3.core.portable_paths import get_portable_paths
from shield_rca.v3.desktop.backend_manager import ManagedBackend
from shield_rca.v3.desktop.offline_ai_pack import PACK_SCHEMA_VERSION, OfflineAIPackManager
from shield_rca.v3.desktop.offline_inference_runtime import OfflineInferenceRuntime
from shield_rca.v3.desktop.single_instance import SingleInstanceGuard


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _make_safe_ridge_zip(out_zip: Path, *, bad_member: str | None = None, corrupt: bool = False) -> Path:
    if corrupt:
        out_zip.write_bytes(b"NOT_A_VALID_ZIP_ARCHIVE")
        return out_zip
    dim = 4
    model_obj = {
        "schema_version": "trinetra-safe-linear-v1",
        "model_id": "test_ridge_4d",
        "architecture": "RIDGE_SAFE_JSON",
        "input_dim": dim,
        "output_dim": dim,
        "coef": [[0.5 if i == j else 0.0 for j in range(dim)] for i in range(dim)],
        "intercept": [0.0] * dim,
        "scaler_mean": None,
        "scaler_scale": None,
    }
    raw_bytes = json.dumps(model_obj).encode("utf-8")
    sh = hashlib.sha256(raw_bytes).hexdigest()
    manifest = {
        "schema_version": PACK_SCHEMA_VERSION,
        "pack_id": "unit-test-pack",
        "pack_version": "1.0.0",
        "publisher": "TRINETRA Research Team",
        "min_trinetra_version": "3.0.0",
        "max_trinetra_version": "3.9.9",
        "models": [{
            "model_id": "test_ridge_4d",
            "architecture": "RIDGE_SAFE_JSON",
            "feature_contract": "network_state_280d",
            "input_dim": 280,
            "output_dim": 280,
            "relative_path": "models/test_ridge.safe.json",
            "sha256": sh,
            "distribution_authorized": True,
        }],
    }
    # Use 280-d match for strict contract validation
    model_280 = {
        "schema_version": "trinetra-safe-linear-v1",
        "model_id": "test_ridge_280d",
        "architecture": "RIDGE_SAFE_JSON",
        "input_dim": 280,
        "output_dim": 280,
        "coef": [[0.1 if i == j else 0.0 for j in range(280)] for i in range(280)],
        "intercept": [0.0] * 280,
        "scaler_mean": None,
        "scaler_scale": None,
    }
    raw280 = json.dumps(model_280).encode("utf-8")
    sh280 = hashlib.sha256(raw280).hexdigest()
    manifest["models"][0]["model_id"] = "test_ridge_280d"
    manifest["models"][0]["sha256"] = sh280

    with zipfile.ZipFile(str(out_zip), "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("TRINETRA-AI-Pack/manifest.json", json.dumps(manifest))
        zf.writestr("TRINETRA-AI-Pack/models/test_ridge.safe.json", raw280)
        zf.writestr("TRINETRA-AI-Pack/checksums/SHA256SUMS.txt", f"{sh280}  models/test_ridge.safe.json\n")
        for d in ("scalers", "schemas", "metadata", "licenses"):
            zf.writestr(f"TRINETRA-AI-Pack/{d}/.keep", "")
        if bad_member:
            zf.writestr(bad_member, b"evil")
    return out_zip


def test_install_pack_from_zip_and_runtime_inference(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "data")
    zp = _make_safe_ridge_zip(tmp_path / "pack.zip")
    mgr = OfflineAIPackManager(paths)

    with pytest.raises(PermissionError):
        mgr.install_pack_from_zip(zp, confirmed=False)

    res = mgr.install_pack_from_zip(zp, confirmed=True)
    assert res["status"] == "REGISTERED"

    rt = OfflineInferenceRuntime(paths, max_cached_models=2)
    st = rt.get_runtime_status()
    assert st["runtime_mode"] == "OFFLINE_AI_AVAILABLE"
    assert st["available_models"] == 1

    inf = rt.run_inference("test_ridge_280d", input_vector=[1.0] * 280)
    assert inf["status"] == "INFERENCE_OK"
    assert inf["evidence_class"] == "PREDICTED"
    assert inf["promotion_status"] == "RESEARCH_ONLY"
    assert inf["output_summary"]["output_shape"] == [1, 280]

    # Zero-padding / wrong dimension strictly rejected
    with pytest.raises(ValueError, match="zero-padding forbidden"):
        rt.run_inference("test_ridge_280d", input_vector=[1.0] * 65)

    # Unload frees cache cleanly
    un = rt.unload_model("test_ridge_280d")
    assert un["status"] == "UNLOADED"
    assert rt.get_runtime_status()["loaded_models"] == []


def test_zip_security_rejections(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "data")
    mgr = OfflineAIPackManager(paths)

    corrupt_zip = _make_safe_ridge_zip(tmp_path / "bad.zip", corrupt=True)
    assert mgr.install_pack_from_zip(corrupt_zip, confirmed=True)["status"] == "CORRUPTED_ARCHIVE"

    trav_zip = _make_safe_ridge_zip(tmp_path / "trav.zip", bad_member="../evil.txt")
    assert mgr.install_pack_from_zip(trav_zip, confirmed=True)["status"] == "UNSAFE_ARCHIVE_MEMBER"

    exe_zip = _make_safe_ridge_zip(tmp_path / "exe.zip", bad_member="TRINETRA-AI-Pack/models/drop.exe")
    assert mgr.install_pack_from_zip(exe_zip, confirmed=True)["status"] == "UNSAFE_ARCHIVE_MEMBER"


def test_single_instance_recovers_stale_dead_pid_lockfile(tmp_path: Path):
    lf = tmp_path / "desktop.lock"
    # Dead PID (guaranteed nonexistent on normal Windows)
    lf.write_text(json.dumps({"pid": 999999, "app_id": "test", "ts": 1.0}), encoding="utf-8")
    g = SingleInstanceGuard(lock_file=lf)
    assert g.acquire() is True
    g.release()
    assert not lf.exists()


def test_backend_manager_isolates_threat_intel_stores_blk05(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "data")
    env = ManagedBackend(paths=paths)._build_env()
    cfg_root = str(paths.subdir("config"))
    db_root = str(paths.subdir("databases"))
    assert env["TRINETRA_IOC_STORE_PATH"].startswith(cfg_root)
    assert env["TRINETRA_ASSET_STORE_PATH"].startswith(cfg_root)
    for k in (
        "TRINETRA_ENDPOINT_DB_PATH", "TRINETRA_MALWARE_DB_PATH", "TRINETRA_FIREWALL_DB_PATH",
        "TRINETRA_CODESEC_DB_PATH", "TRINETRA_RECOVERY_DB_PATH", "TRINETRA_AWM_DB_PATH",
        "TRINETRA_BACKUP_DB_PATH", "TRINETRA_CONTAINMENT_DB_PATH", "TRINETRA_CYBERHEAL_V2_DB_PATH",
    ):
        assert env[k].startswith(db_root), f"{k}={env[k]} not in {db_root}"


def test_runtime_core_only_when_no_pack(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "empty_data")
    rt = OfflineInferenceRuntime(paths)
    assert rt.get_runtime_status()["runtime_mode"] == "CORE_ONLY"
    with pytest.raises(RuntimeError, match="MODEL_PACK_UNAVAILABLE"):
        rt.load_model("any_model")


def test_runtime_concurrent_lru_no_eviction_race(tmp_path: Path):
    """Regression test for Phase 9.19.6 concurrency fix: LRU eviction must never race run_inference."""
    import concurrent.futures
    paths = get_portable_paths(mode="test", data_root=tmp_path / "conc_data")
    zp = _make_safe_ridge_zip(tmp_path / "pack.zip")
    OfflineAIPackManager(paths).install_pack_from_zip(zp, confirmed=True)
    rt = OfflineInferenceRuntime(paths, max_cached_models=1)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(rt.run_inference, "test_ridge_280d", [0.5] * 280) for _ in range(8)]
        outs = [f.result() for f in futs]
    assert all(o["status"] == "INFERENCE_OK" for o in outs)
    assert len(rt.get_runtime_status()["loaded_models"]) <= 1
