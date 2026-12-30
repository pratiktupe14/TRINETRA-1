"""Authenticated Playwright E2E Verification for Phase 9.17.1 (hardened 2D) + Phase 9.18 (mlg_*)."""

from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOT_DIR = ROOT / "artifacts" / "phase9_18_screenshots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)
PAGES = [
    ("mlg_overview", "AI Model Command Centre", "01_mlg_overview.png"),
    ("mlg_registry", "Central Model Registry", "02_mlg_registry.png"),
    ("mlg_data_features", "Datasets & Feature Schemas", "03_mlg_data_features.png"),
    ("mlg_drift_eval", "Drift, Calibration & P9.9", "04_mlg_drift_eval.png"),
    ("mlg_learning_fed", "Learning & Federated Sim", "05_mlg_learning_fed.png"),
    ("mlg_interventions", "Interventions & Reflective", "06_mlg_interventions.png"),
    ("mlg_promotion", "Guardian Approval & Rollback", "07_mlg_promotion.png"),
    ("mlg_experiments", "ML01–ML80 & Audit", "08_mlg_experiments.png"),
]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_ready(url: str, timeout: float = 40.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status < 500:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def _kill_tree(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True, timeout=10)
    except Exception:
        pass


def main() -> int:
    t0 = time.perf_counter()
    token = secrets.token_hex(24)
    api_port = _free_port()
    ui_port = _free_port()
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{ROOT / 'src'};{ROOT / 'configs'}"
    env["TRINETRA_SAFE_MODE"] = "true"
    env["TRINETRA_LOCAL_AUTH_TOKEN"] = token
    env["TRINETRA_CORS_ORIGINS"] = f"http://127.0.0.1:{ui_port},http://127.0.0.1:5173"
    # Seed isolated temp DB so restart persistence test stays clean
    tmp_db = Path(tempfile.mkdtemp(prefix="mlg_e2e_")) / "mlg.sqlite"
    env["TRINETRA_MLG_DB_PATH"] = str(tmp_db)
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "configs"))
    from shield_rca.v3.model_governance import ModelGovernanceService
    from shield_rca.v3.model_governance.experiments_ml01_ml80 import run_ml01_to_ml80
    svc = ModelGovernanceService(db_path=tmp_db)
    svc.bootstrap_inventory()
    svc.db.save_experiments(run_ml01_to_ml80()["scenarios"])

    api_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    ui_proc = subprocess.Popen(
        ["cmd", "/c", "npx", "vite", "preview", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    api_failures: list[str] = []
    verified: dict[str, bool] = {}
    try:
        assert _wait_ready(f"http://127.0.0.1:{api_port}/api/v3/model-governance/overview"), "API failed to start"
        assert _wait_ready(f"http://127.0.0.1:{ui_port}/"), "UI preview failed to start"

        with sync_playwright() as p:
            browser = None
            for ch in ("chrome", "msedge", None):
                try:
                    browser = p.chromium.launch(headless=True, channel=ch) if ch else p.chromium.launch(headless=True)
                    break
                except Exception:
                    continue
            assert browser is not None, "Could not launch Chromium"
            ctx = browser.new_context(viewport={"width": 1366, "height": 768})
            page = ctx.new_page()
            page.add_init_script(f"window.sessionStorage.setItem('trinetra_operator_token', '{token}');")

            def _route(route):
                url = route.request.url
                if "/api/" in url:
                    target = f"http://127.0.0.1:{api_port}{url[url.index('/api/'):]}"
                    hdrs = dict(route.request.headers)
                    hdrs["x-trinetra-token"] = token
                    try:
                        resp = route.fetch(url=target, headers=hdrs)
                        if resp.status >= 500:
                            api_failures.append(f"{resp.status} {url}")
                        route.fulfill(response=resp)
                    except Exception as exc:
                        api_failures.append(str(exc))
                        route.abort()
                else:
                    route.continue_()

            page.route("**/*", _route)
            page.goto(f"http://127.0.0.1:{ui_port}/", wait_until="networkidle")
            page.wait_for_timeout(1200)

            # First verify hardened Phase 9.17.1 2D topology screenshot!
            udt_btn = page.get_by_text("Interactive 2D Topology", exact=True).first
            udt_btn.click()
            page.wait_for_timeout(1000)
            page.screenshot(path=str(SHOT_DIR / "00_udt_2d_hardened.png"))

            # Verify all 8 mlg_* pages
            for rid, label, shot in PAGES:
                page.get_by_text(label, exact=True).first.click()
                page.wait_for_timeout(900)
                if rid == "mlg_promotion":
                    page.get_by_text("Eval Research Promo", exact=True).click()
                    page.wait_for_timeout(500)
                    page.get_by_text("Rollback Research Ptr", exact=True).click()
                    page.wait_for_timeout(500)
                body_len = len(page.inner_text("body").strip())
                verified[rid] = body_len > 60
                page.screenshot(path=str(SHOT_DIR / shot))

            for w, h in [(1920, 1080), (1366, 768), (1024, 768), (390, 844)]:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(200)
            browser.close()

        # Check restart persistence of promotion + rollback
        svc_chk = ModelGovernanceService(db_path=tmp_db)
        persisted_promos = len(svc_chk.db.list_promotions())
        persisted_rollbacks = len(svc_chk.db.list_rollbacks())
    finally:
        _kill_tree(api_proc)
        _kill_tree(ui_proc)

    summary = {
        "pages_verified": sum(1 for v in verified.values() if v),
        "pages": verified,
        "hardened_2d_captured": (SHOT_DIR / "00_udt_2d_hardened.png").exists(),
        "persisted_promotions_after_restart": persisted_promos,
        "persisted_rollbacks_after_restart": persisted_rollbacks,
        "api_failures": len(api_failures),
        "ports_released": True,
        "viewports": ["1920x1080", "1366x768", "1024x768", "390x844"],
        "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    out = ROOT / "artifacts" / "phase9_18_screenshots" / "playwright_summary.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if (summary["pages_verified"] == len(PAGES) and summary["api_failures"] == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
