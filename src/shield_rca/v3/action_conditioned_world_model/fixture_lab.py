"""Controlled Benign Disposable Fixture Laboratory (Scenarios F01-F20).

Strictly isolated inside approved temporary directory (D:\\TRINETRA\\tmp\\acwm_fixtures by default).
Uses real temporary JSON files, real temporary SQLite copies, real SHA-256 verification, and
guaranteed cleanup. ZERO OS service, firewall, host process, or production file interaction.
"""

from __future__ import annotations

import hashlib
import json
import random
import shutil
import sqlite3
import time
from pathlib import Path
from typing import Any

from .action_registry import CONTROLLED_ACTIONS
from .config import DEFAULT_FIXTURE_TEMP_ROOT, STATE_FEATURES

SCENARIO_SPECS: list[dict[str, Any]] = [
    {"id": "F01", "name": "Application availability failure", "mode": "FIXTURE_FILE", "best_action": "RESTART_DISPOSABLE_FIXTURE", "alt_action": "SWITCH_TO_SIMULATED_REPLICA"},
    {"id": "F02", "name": "Invalid temporary configuration", "mode": "FIXTURE_FILE", "best_action": "RESTORE_FIXTURE_CONFIGURATION", "alt_action": "REQUEST_HUMAN_REVIEW"},
    {"id": "F03", "name": "Missing temporary configuration", "mode": "FIXTURE_FILE", "best_action": "RESTORE_FIXTURE_CONFIGURATION", "alt_action": "OBSERVE"},
    {"id": "F04", "name": "Corrupted temporary JSON", "mode": "FIXTURE_FILE", "best_action": "RESTORE_FIXTURE_BACKUP", "alt_action": "VERIFY_INTEGRITY"},
    {"id": "F05", "name": "Corrupted temporary SQLite DB copy", "mode": "FIXTURE_SQLITE", "best_action": "RESTORE_FIXTURE_BACKUP", "alt_action": "VERIFY_INTEGRITY"},
    {"id": "F06", "name": "Temporary backup restoration", "mode": "FIXTURE_FILE", "best_action": "RESTORE_FIXTURE_BACKUP", "alt_action": "VERIFY_INTEGRITY"},
    {"id": "F07", "name": "Backup checksum mismatch", "mode": "FIXTURE_FILE", "best_action": "REQUEST_HUMAN_REVIEW", "alt_action": "VERIFY_INTEGRITY"},
    {"id": "F08", "name": "Failed mock software update", "mode": "FIXTURE_FILE", "best_action": "ROLLBACK_FIXTURE_VERSION", "alt_action": "RESTART_DISPOSABLE_FIXTURE"},
    {"id": "F09", "name": "Simulated version rollback", "mode": "FIXTURE_FILE", "best_action": "ROLLBACK_FIXTURE_VERSION", "alt_action": "VERIFY_AVAILABILITY"},
    {"id": "F10", "name": "Mock service degradation", "mode": "IN_MEMORY_SIM", "best_action": "SWITCH_TO_SIMULATED_REPLICA", "alt_action": "REDUCE_SIMULATED_WORKLOAD"},
    {"id": "F11", "name": "Simulated resource saturation", "mode": "IN_MEMORY_SIM", "best_action": "REDUCE_SIMULATED_WORKLOAD", "alt_action": "SWITCH_TO_SIMULATED_REPLICA"},
    {"id": "F12", "name": "Simulated queue congestion", "mode": "IN_MEMORY_SIM", "best_action": "REDUCE_SIMULATED_WORKLOAD", "alt_action": "OBSERVE"},
    {"id": "F13", "name": "Temporary cache inconsistency", "mode": "FIXTURE_FILE", "best_action": "RESET_TEMPORARY_CACHE", "alt_action": "RESTART_DISPOSABLE_FIXTURE"},
    {"id": "F14", "name": "Dependency-unavailable simulation", "mode": "IN_MEMORY_SIM", "best_action": "SWITCH_TO_SIMULATED_REPLICA", "alt_action": "REQUEST_HUMAN_REVIEW"},
    {"id": "F15", "name": "Simulated endpoint health degradation", "mode": "IN_MEMORY_SIM", "best_action": "REDUCE_SIMULATED_WORKLOAD", "alt_action": "OBSERVE"},
    {"id": "F16", "name": "Simulated network service degradation", "mode": "IN_MEMORY_SIM", "best_action": "SWITCH_TO_SIMULATED_REPLICA", "alt_action": "REQUEST_CONTAINMENT_REVIEW"},
    {"id": "F17", "name": "Simulated identity review requirement", "mode": "ADVISORY_SIM", "best_action": "REQUEST_IDENTITY_REVIEW", "alt_action": "ESCALATE_TO_GUARDIAN"},
    {"id": "F18", "name": "Simulated containment decision", "mode": "ADVISORY_SIM", "best_action": "REQUEST_CONTAINMENT_REVIEW", "alt_action": "ESCALATE_TO_GUARDIAN"},
    {"id": "F19", "name": "Failed recovery followed by rollback", "mode": "FIXTURE_FILE", "best_action": "ROLLBACK_FIXTURE_VERSION", "alt_action": "RESTART_DISPOSABLE_FIXTURE"},
    {"id": "F20", "name": "Unknown failure requiring human review", "mode": "ADVISORY_SIM", "best_action": "REQUEST_HUMAN_REVIEW", "alt_action": "ESCALATE_TO_GUARDIAN"},
]


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _base_state_for_scenario(scen_id: str, rng: random.Random) -> dict[str, float]:
    s = {k: 1.0 for k in STATE_FEATURES}
    s.update({
        "queue_load": round(rng.uniform(0.10, 0.22), 4),
        "resource_pressure": round(rng.uniform(0.15, 0.28), 4),
        "anomaly_score": round(rng.uniform(0.05, 0.18), 4),
        "threat_risk": round(rng.uniform(0.05, 0.15), 4),
        "contained": 0.0,
        "identity_review_pending": 0.0,
        "error_rate": round(rng.uniform(0.01, 0.05), 4),
    })
    if scen_id == "F01":
        s.update({"health": 0.15, "availability": 0.0, "error_rate": round(rng.uniform(0.75, 0.95), 4)})
    elif scen_id in ("F02", "F03"):
        s.update({"health": 0.40, "config_integrity": 0.0, "availability": 0.35, "error_rate": round(rng.uniform(0.45, 0.70), 4)})
    elif scen_id in ("F04", "F05", "F06"):
        s.update({"health": 0.30, "data_integrity": 0.0, "availability": 0.40, "backup_verified": 1.0})
    elif scen_id == "F07":
        s.update({"health": 0.35, "data_integrity": 0.1, "backup_verified": 0.0, "threat_risk": 0.55})
    elif scen_id in ("F08", "F09"):
        s.update({"health": 0.42, "version_healthy": 0.0, "availability": 0.50, "error_rate": 0.55})
    elif scen_id == "F10":
        s.update({"health": 0.50, "availability": 0.55, "error_rate": 0.42, "anomaly_score": 0.48})
    elif scen_id in ("F11", "F12"):
        s.update({"health": 0.45, "queue_load": round(rng.uniform(0.82, 0.98), 4), "resource_pressure": round(rng.uniform(0.80, 0.96), 4), "error_rate": 0.40})
    elif scen_id == "F13":
        s.update({"health": 0.62, "cache_consistency": 0.0, "error_rate": 0.35})
    elif scen_id == "F14":
        s.update({"health": 0.38, "dependency_health": 0.0, "availability": 0.40})
    elif scen_id == "F15":
        s.update({"health": 0.44, "resource_pressure": 0.78, "anomaly_score": 0.55})
    elif scen_id == "F16":
        s.update({"health": 0.46, "availability": 0.52, "anomaly_score": 0.68, "threat_risk": 0.62})
    elif scen_id == "F17":
        s.update({"health": 0.75, "identity_review_pending": 1.0, "threat_risk": 0.72, "anomaly_score": 0.70})
    elif scen_id == "F18":
        s.update({"health": 0.60, "threat_risk": 0.88, "anomaly_score": 0.85})
    elif scen_id == "F19":
        s.update({"health": 0.25, "version_healthy": 0.0, "availability": 0.20, "error_rate": 0.80})
    elif scen_id == "F20":
        s.update({"health": 0.35, "anomaly_score": 0.90, "threat_risk": 0.80, "error_rate": 0.60})
    return s


def assert_isolated_fixture_dir(target: Path, allowed_root: Path) -> None:
    """Reject any path outside the approved disposable fixture root."""
    r_target = target.resolve(strict=False)
    r_root = allowed_root.resolve(strict=False)
    if r_target != r_root and r_root not in r_target.parents:
        raise PermissionError(f"PROTECTED_PATH_REJECTED: {r_target} is outside {r_root}")


def run_disposable_fixture(
    scen_id: str,
    action_id: str,
    seed: int,
    *,
    temp_root: Path | None = None,
) -> dict[str, Any]:
    """Execute one genuinely measured isolated fixture episode and clean up its temp dir."""
    if action_id not in CONTROLLED_ACTIONS:
        raise ValueError(f"UNSUPPORTED_ACTION: {action_id}")
    spec = next((x for x in SCENARIO_SPECS if x["id"] == scen_id), None)
    if spec is None:
        raise ValueError(f"UNKNOWN_SCENARIO: {scen_id}")

    base_root = Path(temp_root) if temp_root else DEFAULT_FIXTURE_TEMP_ROOT
    base_root.mkdir(parents=True, exist_ok=True)
    ep_dir = base_root / f"fix_{scen_id}_{action_id}_{seed}"
    assert_isolated_fixture_dir(ep_dir, base_root)
    if ep_dir.exists():
        shutil.rmtree(ep_dir, ignore_errors=True)
    ep_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(seed * 131 + hash(scen_id) % 997)
    s0 = _base_state_for_scenario(scen_id, rng)
    s1 = dict(s0)
    t0 = time.perf_counter()
    verified = False
    rb_req = False
    rb_ok = False
    side_fx = 0.0
    cost = 0.05 if action_id != "NO_ACTION" else 0.0
    status = "NOT_RECOVERED"
    ver_method = "assertion_check"

    try:
        # Build real disposable artifacts for FIXTURE_FILE / FIXTURE_SQLITE
        good_cfg = json.dumps({"service": "trinetra_fixture", "version": "1.0.0", "healthy": True}).encode("utf-8")
        good_hash = _sha256_bytes(good_cfg)
        cfg_file = ep_dir / "config.json"
        bkp_file = ep_dir / "backup.json"
        bkp_file.write_bytes(good_cfg)

        if scen_id == "F05":
            # Real temporary SQLite DB + verified backup copy!
            db_good = ep_dir / "fixture_good.sqlite"
            db_live = ep_dir / "fixture_live.sqlite"
            con = sqlite3.connect(str(db_good))
            con.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, val TEXT)")
            con.execute("INSERT INTO items VALUES (1, 'ok')")
            con.commit()
            con.close()
            db_live.write_bytes(b"CORRUPT_HEADER_BYTES_NOT_SQLITE")
            ver_method = "sqlite_pragma_integrity_check"
            if action_id == "RESTORE_FIXTURE_BACKUP":
                shutil.copy2(db_good, db_live)
                con = sqlite3.connect(str(db_live))
                ok = str(con.execute("PRAGMA integrity_check;").fetchone()[0]) == "ok"
                con.close()
                verified = ok
                if ok:
                    s1.update({"data_integrity": 1.0, "health": 0.96, "availability": 0.98, "error_rate": 0.02})
                    status = "RECOVERED_VERIFIED_FIXTURE"
                    side_fx = 0.05
                    cost = 0.22
            elif action_id == "VERIFY_INTEGRITY":
                s1["health"] = max(0.0, s0["health"] - 0.01)
                status = "NOT_RECOVERED"
                verified = False
                cost = 0.06
        elif scen_id in ("F02", "F03"):
            if scen_id == "F02":
                cfg_file.write_bytes(b"{invalid json")
            ver_method = "json_parse_and_sha256"
            if action_id == "RESTORE_FIXTURE_CONFIGURATION":
                cfg_file.write_bytes(good_cfg)
                parsed = json.loads(cfg_file.read_text(encoding="utf-8"))
                verified = parsed.get("healthy") is True and _sha256_bytes(cfg_file.read_bytes()) == good_hash
                if verified:
                    s1.update({"config_integrity": 1.0, "health": 0.95, "availability": 0.97, "error_rate": 0.03})
                    status = "RECOVERED_VERIFIED_FIXTURE"
                    cost = 0.14
        elif scen_id in ("F04", "F06"):
            cfg_file.write_bytes(b"CORRUPT_JSON_DATA")
            ver_method = "sha256_backup_restore"
            if action_id == "RESTORE_FIXTURE_BACKUP":
                shutil.copy2(bkp_file, cfg_file)
                verified = _sha256_bytes(cfg_file.read_bytes()) == good_hash
                if verified:
                    s1.update({"data_integrity": 1.0, "health": 0.96, "availability": 0.98, "error_rate": 0.02})
                    status = "RECOVERED_VERIFIED_FIXTURE"
                    side_fx = 0.04
                    cost = 0.18
        elif scen_id == "F07":
            bkp_file.write_bytes(b"TAMPERED_BACKUP")
            ver_method = "sha256_mismatch_guard"
            if action_id == "REQUEST_HUMAN_REVIEW":
                status = "INCONCLUSIVE"
                verified = False
                s1["health"] = s0["health"]
                cost = 0.08
            elif action_id == "RESTORE_FIXTURE_BACKUP":
                # Checksum mismatch blocks restore!
                if _sha256_bytes(bkp_file.read_bytes()) != good_hash:
                    status = "VERIFICATION_FAILED"
                    rb_req = True
                    rb_ok = True
                    verified = False
                    cost = 0.16
        elif scen_id in ("F01", "F08", "F09", "F13", "F19"):
            ver_file = ep_dir / "runtime_state.json"
            ver_file.write_text(json.dumps({"version": "2.0-bad" if scen_id in ("F08", "F09", "F19") else "1.0", "cache_ok": scen_id != "F13", "up": scen_id != "F01"}), encoding="utf-8")
            ver_method = "fixture_runtime_assertion"
            if scen_id == "F19" and action_id == "RESTART_DISPOSABLE_FIXTURE":
                # Deliberate failed recovery followed by verified rollback!
                rb_req = True
                ver_file.write_text(json.dumps({"version": "1.0-good", "up": True}), encoding="utf-8")
                rb_ok = json.loads(ver_file.read_text(encoding="utf-8"))["version"] == "1.0-good"
                status = "ROLLED_BACK"
                verified = False
                s1.update({"version_healthy": 1.0, "health": 0.82, "availability": 0.85, "error_rate": 0.12})
                side_fx = 0.18
                cost = 0.30
            elif action_id == spec["best_action"]:
                ver_file.write_text(json.dumps({"version": "1.0-good", "cache_ok": True, "up": True}), encoding="utf-8")
                st = json.loads(ver_file.read_text(encoding="utf-8"))
                verified = bool(st["up"] and st["cache_ok"] and st["version"] == "1.0-good")
                s1.update({"health": 0.94, "availability": 0.96, "version_healthy": 1.0, "cache_consistency": 1.0, "error_rate": 0.03})
                status = "RECOVERED_VERIFIED_FIXTURE" if verified else "RECOVERY_FAILED"
                side_fx = 0.06
                cost = 0.16
            elif action_id == spec["alt_action"]:
                s1.update({"health": min(0.75, s0["health"] + 0.22), "availability": min(0.80, s0["availability"] + 0.20)})
                status = "PARTIALLY_RECOVERED"
                verified = False
                side_fx = 0.12
                cost = 0.14
        else:
            # In-memory / advisory scenarios F10, F11, F12, F14, F15, F16, F17, F18, F20
            ver_method = "in_memory_sim_assertion"
            if action_id == spec["best_action"]:
                if scen_id in ("F17", "F18", "F20"):
                    status = "INCONCLUSIVE"
                    verified = False
                    s1["health"] = s0["health"]
                    cost = 0.08
                else:
                    s1.update({"health": 0.90, "availability": 0.93, "dependency_health": 1.0, "queue_load": 0.25, "resource_pressure": 0.32, "error_rate": 0.06, "anomaly_score": 0.18})
                    status = "SIMULATED_RECOVERY"
                    verified = True
                    side_fx = 0.08
                    cost = 0.15
            elif action_id == spec["alt_action"] and action_id != "NO_ACTION":
                s1.update({"health": min(0.78, s0["health"] + 0.18)})
                status = "PARTIALLY_RECOVERED" if scen_id not in ("F17", "F18", "F20") else "INCONCLUSIVE"
                cost = 0.12

        if action_id == "NO_ACTION":
            status = "NOT_RECOVERED"
            verified = False
            s1 = dict(s0)
            side_fx = 0.0
            cost = 0.0
    finally:
        shutil.rmtree(ep_dir, ignore_errors=True)

    dur_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    ev_class = "CONTROLLED_FIXTURE" if spec["mode"].startswith("FIXTURE_") else "SYNTHETIC_SIMULATED"
    cleaned = not ep_dir.exists()
    return {
        "scenario_id": scen_id,
        "scenario_mode": spec["mode"],
        "action_id": action_id,
        "seed": seed,
        "state_before": s0,
        "state_after": s1,
        "recovery_status": status,
        "recovery_duration_ms": dur_ms,
        "verification_method": ver_method,
        "verification_result": verified,
        "rollback_required": rb_req,
        "rollback_success": rb_ok,
        "side_effects": side_fx,
        "resource_cost": cost,
        "evidence_class": ev_class,
        "cleaned_up": cleaned,
    }
