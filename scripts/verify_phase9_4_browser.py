"""Playwright live verification for all 14 TRINETRA v3.0 Phase 9.4 Endpoint Intelligence pages."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
OUT_DIR = ROOT / "artifacts" / "phase9_4_screenshots"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PAGES = [
    ("epi_command_centre", "Endpoint Command Centre"),
    ("epi_device_inventory", "EP Device Inventory"),
    ("epi_resource_monitor", "Live Resource Monitor"),
    ("epi_process_intel", "EP Process Intelligence"),
    ("epi_service_intel", "Service Intelligence"),
    ("epi_app_health", "Application Health"),
    ("epi_windows_events", "Windows Event Intel"),
    ("epi_linux_events", "Linux Event Intel"),
    ("epi_file_integrity", "File Integrity Centre"),
    ("epi_software_inventory", "Software & Updates"),
    ("epi_security_posture", "EP Security Posture"),
    ("epi_behaviour_anomaly", "Behaviour & Anomaly"),
    ("epi_timeline", "EP Timeline"),
    ("epi_telemetry_governance", "Telemetry Governance"),
]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_port(port: int, timeout: float = 35.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def main() -> int:
    api_port = _free_port()
    ui_port = _free_port()
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'}"
    env["TRINETRA_DATASET_ROOT"] = r"D:\TRINETRA\dataset"

    api_log = OUT_DIR / "api_server.log"
    api_log_f = api_log.open("w", encoding="utf-8")
    api_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(api_port), "--log-level", "info"],
        cwd=str(ROOT), env=env, stdout=api_log_f, stderr=subprocess.STDOUT,
    )
    ui_proc = subprocess.Popen(
        ["npx.cmd", "vite", "preview", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    try:
        if not _wait_port(api_port, 60) or not _wait_port(ui_port, 35):
            print("ERROR: servers failed to start")
            return 2

        ready = False
        for _ in range(90):
            if api_proc.poll() is not None:
                print("API_EXITED:", api_proc.returncode, api_log.read_text(encoding="utf-8", errors="replace")[-1000:])
                return 3
            try:
                b = urllib.request.urlopen(f"http://127.0.0.1:{api_port}/api/v3/endpoint-intelligence/overview", timeout=2).read()
                if b"endpoint_ref" in b:
                    ready = True
                    break
            except Exception:
                time.sleep(0.5)
        if not ready:
            print("API_NOT_READY")
            return 3

        results = []
        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception:
                try:
                    browser = p.chromium.launch(headless=True, channel="chrome")
                except Exception:
                    browser = p.chromium.launch(headless=True, channel="msedge")
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()

            def _reroute(route):
                url = route.request.url
                if "/api/v3/endpoint-intelligence/" in url:
                    suffix = url.split("/api/", 1)[1]
                    target = f"http://127.0.0.1:{api_port}/api/{suffix}"
                    try:
                        resp = context.request.fetch(target, method=route.request.method, headers={"Accept": "application/json"})
                        route.fulfill(status=resp.status, content_type=resp.headers.get("content-type", "application/json"), headers={"access-control-allow-origin": "*"}, body=resp.body())
                    except Exception as exc:
                        route.fulfill(status=502, content_type="application/json", body=json.dumps({"detail": str(exc)}))
                elif "/api/" in url:
                    route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body="{}")
                else:
                    route.continue_()

            page.route("**/*", _reroute)
            c_errs: list[str] = []
            p_errs: list[str] = []
            page.on("console", lambda m: c_errs.append(m.text) if m.type == "error" and "favicon" not in m.text.lower() and "401" not in m.text.lower() else None)
            page.on("pageerror", lambda e: p_errs.append(str(e)))

            page.goto(f"http://127.0.0.1:{ui_port}/", wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(1200)

            for idx, (pid, label) in enumerate(PAGES, 1):
                cs, ps = len(c_errs), len(p_errs)
                # Close operator auth modal if triggered by a prior HTTP 401 protected read (e.g. processes)
                if page.locator('[role="dialog"]').count() > 0:
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(300)
                    if page.locator('[role="dialog"]').count() > 0:
                        close_btn = page.locator('[role="dialog"] button').filter(has_text="Cancel").first
                        if close_btn.count() > 0:
                            close_btn.click()
                        else:
                            page.locator('[role="dialog"] button').first.click()
                        page.wait_for_timeout(300)
                btn = page.get_by_role("button", name=label, exact=True).last
                btn.scroll_into_view_if_needed(timeout=10000)
                btn.click(timeout=10000)
                page.wait_for_timeout(1200)
                text = page.locator("main").inner_text(timeout=10000) if page.locator("main").count() else page.inner_text("body")
                if idx in (1, 2, 5, 11, 13, 14):
                    page.screenshot(path=str(OUT_DIR / f"{idx:02d}_{pid}.png"), full_page=False)
                new_c = [e for e in c_errs[cs:] if "ws://" not in e.lower() and "websocket" not in e.lower() and "err_connection_refused" not in e.lower()]
                new_p = p_errs[ps:]
                has_fetch = "failed to fetch" in text.lower()
                ok = (len(text.strip()) > 60) and (not has_fetch) and len(new_c) == 0 and len(new_p) == 0
                results.append({"id": pid, "label": label, "ok": ok, "fetch_err": has_fetch, "chars": len(text.strip()), "c_err": len(new_c), "p_err": len(new_p)})
                print(f"[{idx:02d}/14] {pid}: ok={ok} fetch_err={has_fetch} chars={len(text.strip())} c_err={len(new_c)} p_err={len(new_p)}")
            browser.close()

        summary = {"total": len(results), "passed": sum(1 for r in results if r["ok"]), "results": results}
        (OUT_DIR / "phase9_4_playwright_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"PLAYWRIGHT_SUMMARY: {summary['passed']}/{summary['total']} passed")
        return 0 if summary["passed"] == summary["total"] else 1
    finally:
        for proc in (api_proc, ui_proc):
            try:
                proc.terminate()
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        try:
            api_log_f.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
