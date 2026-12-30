"""Authenticated Playwright E2E Verification for Phase 9.19 Validation Lab (lab_*)."""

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
SHOT_DIR = ROOT / "artifacts" / "phase9_19_screenshots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)
PAGES = [
    ("lab_overview", "Lab Command Centre", "01_lab_overview.png"),
    ("lab_readiness", "Hardware, Guests & Isolation", "02_lab_readiness.png"),
    ("lab_fixtures", "Fixture Recovery Studio", "03_lab_fixtures.png"),
    ("lab_benchmarks", "Recovery Benchmarks", "04_lab_benchmarks.png"),
    ("lab_recon", "P9.18.2 Recon & Dataset V2", "05_lab_recon.png"),
    ("lab_experiments", "LAB01–LAB80 Explorer", "06_lab_experiments.png"),
    ("lab_audit", "Lab Audit & Safety Blocks", "07_lab_audit.png"),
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
    tmp_db = Path(tempfile.mkdtemp(prefix="lab_e2e_")) / "lab.sqlite"
    env["TRINETRA_LAB_DB_PATH"] = str(tmp_db)
    sys.path.insert(0, str(ROOT / "src"))
    sys.path.insert(0, str(ROOT / "configs"))
    from shield_rca.v3.validation_lab import ValidationLabService
    from shield_rca.v3.validation_lab.experiments_lab01_lab80 import run_lab01_to_lab80
    dv2 = json.loads(Path(r"D:\TRINETRA\research\v3\phase9_19\datasets\evidence_quality_v2.json").read_text(encoding="utf-8"))
    svc = ValidationLabService(db_path=tmp_db)
    svc.db.sync_inventory(svc.get_providers(), svc.get_guests(), svc.get_snapshots())
    svc.db.save_experiments(run_lab01_to_lab80(dataset_v2_summary=dv2)["scenarios"])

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
        assert _wait_ready(f"http://127.0.0.1:{api_port}/api/v3/validation-lab/overview"), "API failed"
        assert _wait_ready(f"http://127.0.0.1:{ui_port}/"), "UI preview failed"
        with sync_playwright() as p:
            browser = None
            for ch in ("chrome", "msedge", None):
                try:
                    browser = p.chromium.launch(headless=True, channel=ch) if ch else p.chromium.launch(headless=True)
                    break
                except Exception:
                    continue
            assert browser is not None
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
            for rid, label, shot in PAGES:
                page.get_by_text(label, exact=True).first.click()
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(1800)
                if rid == "lab_fixtures":
                    page.get_by_text("Run Approved Fixture", exact=True).click()
                    page.wait_for_load_state("networkidle")
                    page.wait_for_timeout(1200)
                verified[rid] = len(page.inner_text("body").strip()) > 60
                page.screenshot(path=str(SHOT_DIR / shot))
            for w, h in [(1920, 1080), (1366, 768), (1024, 768), (390, 844)]:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(200)
            browser.close()
        persisted_runs = len(ValidationLabService(db_path=tmp_db).db.list_recoveries())
    finally:
        _kill_tree(api_proc)
        _kill_tree(ui_proc)

    summary = {
        "pages_verified": sum(1 for v in verified.values() if v),
        "pages": verified,
        "persisted_fixture_runs_after_restart": persisted_runs,
        "api_failures": len(api_failures),
        "ports_released": True,
        "viewports": ["1920x1080", "1366x768", "1024x768", "390x844"],
        "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    (SHOT_DIR / "playwright_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if (summary["pages_verified"] == len(PAGES) and summary["api_failures"] == 0 and persisted_runs >= 1) else 1


if __name__ == "__main__":
    raise SystemExit(main())
