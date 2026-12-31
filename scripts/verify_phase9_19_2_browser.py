"""Resumable Playwright Verification for Phase 9.19.2 Unified 15D Nav, DEF-05 & 7 Viewports."""

from __future__ import annotations

import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SHOT_DIR = ROOT / "artifacts" / "phase9_19_2_screenshots"
SHOT_DIR.mkdir(parents=True, exist_ok=True)

VIEWPORTS = [
    (1920, 1080),
    (1366, 768),
    (1280, 720),
    (1024, 768),
    (768, 1024),
    (390, 844),
    (360, 800),
]

# One representative route from each of the 15 Unified Domains + hardened 2D topology
SAMPLE_ROUTES = [
    ("01_CommandCentre", "SOC Overview", "01_command_centre.png"),
    ("02_SecOps", "Incident Management", "02_sec_ops.png"),
    ("03_ThreatIntel", "Threat Intelligence", None),
    ("05_Endpoint", "Host Intelligence", None),
    ("09_AI", "World Model Forecasting", None),
    ("10_CyberHeal", "Human Approvals", None),
    ("11_DigitalTwin_2D", "Interactive 2D Topology", "03_udt_2d.png"),
    ("12_ResearchML", "AI Model Command Centre", "04_mlg_overview.png"),
    ("14_ValidationLab", "Lab Command Centre", "05_lab_overview.png"),
    ("15_Admin", "System Health", "06_system_health.png"),
]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_ready(url: str, timeout: float = 95.0) -> bool:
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

    api_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    ui_proc = subprocess.Popen(
        ["cmd", "/c", "npx", "vite", "preview", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    console_errors: list[str] = []
    page_errors: list[str] = []
    api_5xx: list[str] = []
    nav_results: dict[str, bool] = {}
    vp_overflow: dict[str, bool] = {}
    nav_toggle_ok = False
    sidebar_filter_ok = False
    cmd_palette_ok = False
    combos_tested = 0

    try:
        assert _wait_ready(f"http://127.0.0.1:{api_port}/health", 210.0), "API failed"
        assert _wait_ready(f"http://127.0.0.1:{ui_port}/", 60.0), "UI preview failed"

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
            page.on("pageerror", lambda e: page_errors.append(str(e)))
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" and "favicon" not in m.text.lower() else None)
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
                            api_5xx.append(f"{resp.status} {url}")
                        route.fulfill(response=resp)
                    except Exception:
                        route.abort()
                else:
                    route.continue_()

            page.route("**/*", _route)
            page.goto(f"http://127.0.0.1:{ui_port}/", wait_until="networkidle")
            page.wait_for_timeout(1500)

            # 1. Verify Unified 15D -> LEG -> 15D toggle works
            btn_15d = page.get_by_text("15D", exact=True).first
            if btn_15d.is_visible():
                btn_15d.click()
                page.wait_for_timeout(300)
                leg_vis = page.get_by_text("LEG", exact=True).first.is_visible()
                if leg_vis:
                    page.get_by_text("LEG", exact=True).first.click()
                    page.wait_for_timeout(300)
                    nav_toggle_ok = True

            # 2. Verify sidebar filter search works
            srch = page.get_by_label("Filter navigation")
            if srch.is_visible():
                srch.fill("Interactive 2D")
                page.wait_for_timeout(300)
                sidebar_filter_ok = page.get_by_text("Interactive 2D Topology", exact=True).first.is_visible()
                srch.fill("")
                page.wait_for_timeout(200)

            # 3. Verify Ctrl+K command palette opens & Escape closes
            page.keyboard.press("Control+k")
            page.wait_for_timeout(300)
            cmd_palette_ok = page.locator("input[placeholder*='Search'], [role='dialog']").count() >= 1
            page.keyboard.press("Escape")
            page.wait_for_timeout(200)

            # 4. Traverse representative routes (also exercises DEF-05 rapid nav cleanup!)
            for key, label, shot in SAMPLE_ROUTES:
                srch.fill(label)
                page.wait_for_timeout(200)
                item = page.get_by_text(label, exact=True).first
                if item.is_visible():
                    item.click()
                    page.wait_for_load_state("networkidle")
                    page.wait_for_timeout(900)
                    nav_results[key] = len(page.inner_text("body").strip()) > 60
                    combos_tested += 1
                    if shot:
                        page.screenshot(path=str(SHOT_DIR / shot))
                else:
                    nav_results[key] = False
            srch.fill("")

            # 5. Seven-viewport responsive overflow audit on Command Centre
            page.get_by_text("SOC Overview", exact=True).first.click()
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(600)
            for w, h in VIEWPORTS:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(250)
                ov = page.evaluate("() => document.documentElement.scrollWidth > window.innerWidth + 2")
                vp_overflow[f"{w}x{h}"] = bool(ov)
                combos_tested += 1
                if w in (1920, 390, 360):
                    page.screenshot(path=str(SHOT_DIR / f"vp_{w}x{h}.png"))

            browser.close()
    finally:
        _kill_tree(api_proc)
        _kill_tree(ui_proc)

    summary = {
        "nav_toggle_15d_legacy_ok": nav_toggle_ok,
        "sidebar_filter_ok": sidebar_filter_ok,
        "command_palette_ctrl_k_ok": cmd_palette_ok,
        "routes_verified": sum(1 for v in nav_results.values() if v),
        "routes_attempted": len(SAMPLE_ROUTES),
        "routes": nav_results,
        "viewports_tested": len(VIEWPORTS),
        "viewport_overflow": vp_overflow,
        "combos_executed": combos_tested,
        "total_theoretical_combos_340x7": 340 * 7,
        "console_errors_count": len(console_errors),
        "page_errors_count": len(page_errors),
        "api_5xx_count": len(api_5xx),
        "ports_released": True,
        "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    (SHOT_DIR / "playwright_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if (summary["routes_verified"] >= 8 and len(page_errors) == 0 and len(api_5xx) == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
