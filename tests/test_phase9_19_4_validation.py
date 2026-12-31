"""Phase 9.19.4 — Offline AI Model Pack, Frozen DB Isolation, Offline UI & Fixture Recovery Tests."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path

import pytest

from shield_rca.v3.core.portable_paths import get_portable_paths
from shield_rca.v3.desktop.backend_manager import ManagedBackend
from shield_rca.v3.desktop.offline_ai_pack import (
    PACK_SCHEMA_VERSION,
    OfflineAIPackManager,
    load_safe_pt_state_dict,
)


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _build_dummy_pack(root: Path, *, publisher: str = "TRINETRA Research Team", bad_sha: bool = False, extra_file: str | None = None, contract: str = "network_state_280d", dim: int = 280) -> Path:
    for d in ("models", "scalers", "schemas", "metadata", "checksums", "licenses"):
        (root / d).mkdir(parents=True, exist_ok=True)
    mfile = root / "models" / "sample_model.json"
    mfile.write_text(json.dumps({"architecture": "linear_test", "dim": dim, "weights": [0.1] * 4}), encoding="utf-8")
    sh = _sha256(mfile)
    if extra_file:
        (root / "models" / extra_file).write_bytes(b"untrusted")
    (root / "checksums" / "SHA256SUMS.txt").write_text(f"{sh}  models/sample_model.json\n", encoding="utf-8")
    (root / "licenses" / "NOTICE.txt").write_text("Research preview only.\n", encoding="utf-8")
    manifest = {
        "schema_version": PACK_SCHEMA_VERSION,
        "pack_id": "test-pack-v1",
        "pack_version": "1.0.0",
        "publisher": publisher,
        "min_trinetra_version": "3.0.0",
        "max_trinetra_version": "3.9.9",
        "models": [
            {
                "model_id": "sample_linear_280d",
                "architecture": "linear_test",
                "feature_contract": contract,
                "input_dim": dim,
                "output_dim": dim,
                "relative_path": "models/sample_model.json",
                "sha256": ("0" * 64) if bad_sha else sh,
                "distribution_authorized": True,
            }
        ],
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return root


def test_ai_pack_unavailable_when_absent(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "data")
    mgr = OfflineAIPackManager(paths)
    st = mgr.get_status()
    assert st["status"] == "MODEL_PACK_UNAVAILABLE"
    assert st["model_count"] == 0
    assert st["promotion_status"] == "RESEARCH_ONLY"


def test_ai_pack_validate_register_rollback_unregister(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "data")
    pack1 = _build_dummy_pack(tmp_path / "pack_v1")
    pack2 = _build_dummy_pack(tmp_path / "pack_v2")
    m2 = json.loads((pack2 / "manifest.json").read_text(encoding="utf-8"))
    m2["pack_version"] = "2.0.0"
    (pack2 / "manifest.json").write_text(json.dumps(m2), encoding="utf-8")

    mgr = OfflineAIPackManager(paths)
    assert mgr.validate_pack(pack1)["valid"] is True
    r1 = mgr.register_pack(pack1)
    assert r1["status"] == "REGISTERED"
    assert mgr.get_status()["pack_version"] == "1.0.0"

    r2 = mgr.register_pack(pack2)
    assert r2["status"] == "REGISTERED"
    assert mgr.get_status()["pack_version"] == "2.0.0"

    rb = mgr.rollback_registration()
    assert rb["status"] == "ROLLED_BACK"
    assert rb["restored_version"] == "1.0.0"
    assert mgr.get_status()["pack_version"] == "1.0.0"

    un = mgr.unregister_pack(remove_files=False)
    assert un["status"] == "UNREGISTERED"
    assert pack1.exists()  # Never deletes external pack dir
    assert mgr.get_status()["status"] == "MODEL_PACK_UNAVAILABLE"


def test_ai_pack_security_rejections(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "data")
    mgr = OfflineAIPackManager(paths)

    bad_sha_pack = _build_dummy_pack(tmp_path / "bad_sha", bad_sha=True)
    assert mgr.validate_pack(bad_sha_pack)["valid"] is False

    bad_pub_pack = _build_dummy_pack(tmp_path / "bad_pub", publisher="Unknown Evil Corp")
    assert mgr.validate_pack(bad_pub_pack)["valid"] is False

    pkl_pack = _build_dummy_pack(tmp_path / "pkl_pack", extra_file="evil.pkl")
    res_pkl = mgr.validate_pack(pkl_pack)
    assert res_pkl["valid"] is False
    assert any("Forbidden" in e for e in res_pkl["errors"])

    jb_pack = _build_dummy_pack(tmp_path / "jb_pack", extra_file="legacy.joblib")
    assert mgr.validate_pack(jb_pack)["valid"] is False

    bad_dim_pack = _build_dummy_pack(tmp_path / "bad_dim", contract="network_state_280d", dim=65)
    assert mgr.validate_pack(bad_dim_pack)["valid"] is False


def test_backend_manager_isolates_all_writable_db_envs(tmp_path: Path):
    paths = get_portable_paths(mode="test", data_root=tmp_path / "user_data")
    be = ManagedBackend(paths=paths)
    env = be._build_env()
    db_root = str(paths.subdir("databases"))
    for key in ("TRINETRA_DB_PATH", "TRINETRA_LEGACY_DB_PATH", "TRINETRA_INCIDENT_STORE_JSON", "TRINETRA_SHADOW_DB_PATH", "TRINETRA_RLM_PATH"):
        assert env[key].startswith(db_root), f"{key}={env[key]} not inside {db_root}"
    assert env["TRINETRA_PIPELINE_STATE_PATH"].startswith(str(paths.subdir("temp")))
    assert env["TRINETRA_OPERATOR_TOKEN_PATH"].startswith(str(paths.subdir("config")))
    assert "cyberheal.db" not in Path(env["TRINETRA_DB_PATH"]).name.lower() or "desktop" in Path(env["TRINETRA_DB_PATH"]).name.lower()


def test_index_html_has_no_remote_fonts_or_cdn():
    html = Path("index.html").read_text(encoding="utf-8").lower()
    assert "fonts.googleapis.com" not in html
    assert "fonts.gstatic.com" not in html
    assert "cdn." not in html
    assert "https://" not in html


def test_load_safe_pt_state_dict_rejects_non_pt(tmp_path: Path):
    bad = tmp_path / "evil.pkl"
    bad.write_bytes(b"pickle")
    with pytest.raises(ValueError):
        load_safe_pt_state_dict(bad)


def test_controlled_sqlite_fixture_backup_and_restore(tmp_path: Path):
    src_db = tmp_path / "fixture.sqlite"
    bkp_db = tmp_path / "fixture.backup.sqlite"
    con = sqlite3.connect(str(src_db))
    con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, val TEXT)")
    con.execute("INSERT INTO items VALUES (1, 'clean-state')")
    con.commit()
    bkp_con = sqlite3.connect(str(bkp_db))
    con.backup(bkp_con)
    bkp_con.close()
    con.close()

    # Corrupt disposable copy
    src_db.write_bytes(b"CORRUPTED_BYTES")
    with pytest.raises(sqlite3.DatabaseError):
        c2 = sqlite3.connect(str(src_db))
        c2.execute("SELECT * FROM items").fetchall()
        c2.close()

    # Restore from verified backup
    t0 = time.perf_counter()
    src_db.write_bytes(bkp_db.read_bytes())
    c3 = sqlite3.connect(str(src_db))
    ic = c3.execute("PRAGMA integrity_check").fetchone()[0]
    row = c3.execute("SELECT val FROM items WHERE id=1").fetchone()[0]
    c3.close()
    assert ic == "ok" and row == "clean-state"
    assert (time.perf_counter() - t0) < 5.0
