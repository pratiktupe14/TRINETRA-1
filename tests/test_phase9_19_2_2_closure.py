"""Phase 9.19.2.2 Closure Tests: DEF-06 Cache Correctness & PAUSED_RESOURCE_GUARD Contract."""

from __future__ import annotations

import concurrent.futures
import time
from pathlib import Path

import numpy as np
import pytest

from api import v3_application_recovery_routes as ar_routes
from shield_rca.world_model.shadow_intelligence_service import ShadowIntelligenceService

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_def06_ar_reconciliation_cache_single_flight_invalidation_and_error(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify cold, warm, single-flight concurrency, TTL expiry, invalidation, and no error caching."""
    calls = {"n": 0}
    fail_flag = {"on": False}

    def _fake_recon():
        calls["n"] += 1
        time.sleep(0.05)
        if fail_flag["on"]:
            raise RuntimeError("simulated refresh error")
        return {"total_scenarios": 40, "phase": "9.12.1", "marker": calls["n"]}

    monkeypatch.setattr(ar_routes, "reconcile_ar01_ar40", _fake_recon)
    monkeypatch.setattr(ar_routes, "_AR_RECON_TTL_S", 0.25)
    ar_routes.invalidate_ar_reconciliation_cache("test_start")

    # 1. Cold + 6 concurrent requests -> single-flight computes ONCE
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
        results = list(ex.map(lambda _: ar_routes.ar_reconciliation(), range(6)))
    assert calls["n"] == 1
    assert all(r["total_scenarios"] == 40 for r in results)
    assert sum(1 for r in results if r["cache_meta"]["cached"] is False) == 1
    assert all(r["cache_meta"]["scope"] == "GLOBAL_READ_ONLY_FIXTURE" for r in results)
    assert all(r["cache_meta"]["stale_policy"] == "NO_STALE_FALLBACK_ON_ERROR" for r in results)

    # 2. Warm hit reuses cached value
    warm = ar_routes.ar_reconciliation()
    assert warm["cache_meta"]["cached"] is True
    assert warm["marker"] == 1
    assert calls["n"] == 1

    # 3. Explicit invalidation increments generation & recomputes
    inv = ar_routes.invalidate_ar_reconciliation_cache("fixture_updated")
    assert inv["invalidated"] is True
    after_inv = ar_routes.ar_reconciliation()
    assert after_inv["cache_meta"]["cached"] is False
    assert after_inv["marker"] == 2
    assert after_inv["cache_meta"]["generation"] == inv["generation"]

    # 4. TTL expiration recomputes cleanly
    time.sleep(0.30)
    expired = ar_routes.ar_reconciliation()
    assert expired["cache_meta"]["cached"] is False
    assert expired["marker"] == 3

    # 5. Failed refresh is NOT cached, never returns stale snapshot, and surfaces sanitized HTTP 503 (DEF-9197-02)
    from fastapi import HTTPException

    ar_routes.invalidate_ar_reconciliation_cache("test_err")
    fail_flag["on"] = True
    with pytest.raises(HTTPException) as exc_info:
        ar_routes.ar_reconciliation()
    assert exc_info.value.status_code == 503
    assert exc_info.value.detail["error_code"] == "RECOVERY_FIXTURE_UNAVAILABLE"
    assert ar_routes._AR_RECON_CACHE["data"] is None
    fail_flag["on"] = False
    recovered = ar_routes.ar_reconciliation()
    assert recovered["cache_meta"]["cached"] is False
    assert recovered["total_scenarios"] == 40

    ar_routes.invalidate_ar_reconciliation_cache("test_cleanup")


def test_paused_resource_guard_includes_model_id_and_safe_mode(tmp_path: Path) -> None:
    """PAUSED_RESOURCE_GUARD response must include model_id & safe_mode_enforced (no KeyError)."""
    svc = ShadowIntelligenceService(repo_root=REPO_ROOT, db_path=tmp_path / "sh.db", enabled=True)
    svc._simulated_resource_override = {"ram_free_gb": 0.05, "gpu_ok": True}
    try:
        res = svc.evaluate_sync(
            state_input=np.zeros((8, 280), dtype=np.float32),
            domain="cic17",
            model_override_id="cand_c_temporal_residual",
        )
        assert res["evaluation_status"] == "PAUSED_RESOURCE_GUARD"
        assert res["model_id"] == "cand_c_temporal_residual"
        assert res["safe_mode_enforced"] is True
        assert res["production_unaffected"] is True
        assert res["abstention_status"] is True
    finally:
        svc._simulated_resource_override = None
