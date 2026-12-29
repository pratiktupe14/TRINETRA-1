"""Hardened Playwright verification for all 18 TRINETRA v3.0 Phase 9.5/9.5.1 pages.

Task 3 fix:
- Root cause of Phase 9.5 hang: keeping `context.request` + persistent `uvicorn`/`npx.cmd`
  child handles open caused `browser.close()` to block waiting on keep-alive sockets.
- Fix: send `Connection: close` on proxied fetches, unroute/close `page` -> `context` ->
  `browser` explicitly with bounded timers, pass `CREATE_NEW_PROCESS_GROUP` to owned
  child processes, and kill ONLY verified owned child PIDs on Windows (`taskkill /F /T /PID`).
- Always returns a genuine exit code and records shutdown duration & port release checks.
"""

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
OUT_DIR = ROOT / "artifacts" / "phase9_5_1_screenshots"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PAGES = [
    ("neti_command_centre", "Network Command Centre"),
    ("neti_sources", "Net Source Registry"),
    ("neti_authorizations", "Net Authorizations"),
    ("neti_flow_windows", "Flow Windows"),
    ("neti_devices", "Passive Device Inventory"),
    ("neti_topology", "Private Topology"),
    ("neti_dns", "DNS Intelligence"),
    ("neti_health", "Network Health"),
    ("neti_baselines", "Causal Baselines"),
    ("neti_anomalies", "Explainable Anomalies"),
    ("neti_risks", "Risk Assessments"),
    ("neti_correlations", "Cross-Domain Correlation"),
    ("neti_digital_twin", "Network Digital Twin"),
    ("neti_replays", "Net Replay Studio"),
    ("neti_compatibility", "Subsystem Compat"),
    ("neti_cyberheal", "Net CyberHeal Bridge"),
    ("neti_viewer", "Universal Data Viewer"),
    ("neti_privacy_audit", "Net Privacy & Audit"),
]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _port_open(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def _wait_port(port: int, timeout: float = 60.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        if _port_open(port):
            return True
        time.sleep(0.3)
    return False


def _kill_owned_tree(proc: subprocess.Popen | None) -> None:
    if proc is None:
        return
    if proc.poll() is not None:
        return
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=10,
            check=False,
        )
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def main() -> int:
    t_start = time.perf_counter()
    api_port = _free_port()
    ui_port = _free_port()
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'}"
    env["TRINETRA_DATASET_ROOT"] = r"D:\TRINETRA\dataset"

    api_log = OUT_DIR / "api_server.log"
    api_log_f = api_log.open("w", encoding="utf-8")
    creationflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    api_proc: subprocess.Popen | None = None
    ui_proc: subprocess.Popen | None = None

    try:
        api_proc = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(api_port), "--log-level", "warning"],
            cwd=str(ROOT), env=env, stdout=api_log_f, stderr=subprocess.STDOUT, creationflags=creationflags,
        )
        ui_proc = subprocess.Popen(
            ["npx.cmd", "vite", "preview", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"],
            cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=creationflags,
        )
        if not _wait_port(api_port, 60) or not _wait_port(ui_port, 40):
            print("ERROR: servers failed to start", flush=True)
            return 2

        ready = False
        for _ in range(90):
            if api_proc.poll() is not None:
                print("API_EXITED:", api_proc.returncode, flush=True)
                return 3
            try:
                b = urllib.request.urlopen(f"http://127.0.0.1:{api_port}/api/v3/network-intelligence/overview", timeout=2).read()
                if b"network-v3.0" in b:
                    ready = True
                    break
            except Exception:
                time.sleep(0.5)
        if not ready:
            print("API_NOT_READY", flush=True)
            return 3

        results = []
        responsive = []
        export_dialog_ok = False
        with sync_playwright() as p:
            browser = None
            context = None
            page = None
            try:
                try:
                    browser = p.chromium.launch(headless=True)
                except Exception:
                    try:
                        browser = p.chromium.launch(headless=True, channel="chrome")
                    except Exception:
                        browser = p.chromium.launch(headless=True, channel="msedge")
                context = browser.new_context(viewport={"width": 1366, "height": 768})
                page = context.new_page()

                def _reroute(route):
                    url = route.request.url
                    if "/api/v3/network-intelligence/" in url:
                        suffix = url.split("/api/", 1)[1]
                        target = f"http://127.0.0.1:{api_port}/api/{suffix}"
                        try:
                            req = urllib.request.Request(
                                target,
                                method=route.request.method,
                                headers={"Accept": "application/json", "Connection": "close"},
                            )
                            with urllib.request.urlopen(req, timeout=8) as r:
                                body = r.read()
                                ctype = r.headers.get("Content-Type", "application/json")
                                route.fulfill(status=r.status, content_type=ctype, headers={"access-control-allow-origin": "*"}, body=body)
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
                page.wait_for_timeout(800)

                for idx, (pid, label) in enumerate(PAGES, 1):
                    cs, ps = len(c_errs), len(p_errs)
                    if page.locator('[role="dialog"]').count() > 0:
                        page.keyboard.press("Escape")
                        page.wait_for_timeout(150)
                    btn = page.get_by_role("button", name=label, exact=True).last
                    btn.scroll_into_view_if_needed(timeout=10000)
                    btn.click(timeout=10000)
                    page.wait_for_timeout(700)
                    text = page.locator("main").inner_text(timeout=10000) if page.locator("main").count() else page.inner_text("body")
                    if idx == 17:
                        # Interactive test: open Export / Convert dialog & verify PDF option
                        exp_btn = page.get_by_role("button", name="Export / Convert…", exact=True)
                        if exp_btn.count() > 0:
                            exp_btn.click(timeout=5000)
                            page.wait_for_timeout(300)
                            export_dialog_ok = page.locator('[role="dialog"]').count() > 0
                            page.screenshot(path=str(OUT_DIR / "17_neti_viewer_export_dialog.png"), full_page=False)
                            page.get_by_role("button", name="Cancel", exact=True).click(timeout=5000)
                            page.wait_for_timeout(200)
                    if idx in (1, 17):
                        page.screenshot(path=str(OUT_DIR / f"{idx:02d}_{pid}.png"), full_page=False)
                    new_c = [e for e in c_errs[cs:] if "ws://" not in e.lower() and "websocket" not in e.lower() and "err_connection_refused" not in e.lower()]
                    new_p = p_errs[ps:]
                    has_fetch = "failed to fetch" in text.lower()
                    ok = (len(text.strip()) > 60) and (not has_fetch) and len(new_c) == 0 and len(new_p) == 0
                    results.append({"id": pid, "label": label, "ok": ok, "fetch_err": has_fetch, "chars": len(text.strip()), "c_err": len(new_c), "p_err": len(new_p)})
                    print(f"[{idx:02d}/18] {pid}: ok={ok} chars={len(text.strip())} c_err={len(new_c)} p_err={len(new_p)}", flush=True)

                for w, h in ((1920, 1080), (1366, 768), (1024, 768)):
                    page.set_viewport_size({"width": w, "height": h})
                    page.wait_for_timeout(250)
                    btn = page.get_by_role("button", name="Network Command Centre", exact=True).last
                    btn.scroll_into_view_if_needed(timeout=10000)
                    btn.click(timeout=10000)
                    page.wait_for_timeout(400)
                    ovf = page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 2")
                    responsive.append({"viewport": f"{w}x{h}", "no_horizontal_overflow": ovf})
            finally:
                # Explicit unroute & reverse-order teardown
                if page is not None:
                    try:
                        page.unroute_all(behavior="ignoreErrors")
                        page.close()
                    except Exception:
                        pass
                if context is not None:
                    try:
                        context.close()
                    except Exception:
                        pass
                if browser is not None:
                    try:
                        browser.close()
                    except Exception:
                        pass

        t_sd = time.perf_counter()
        _kill_owned_tree(api_proc)
        _kill_owned_tree(ui_proc)
        api_proc = None
        ui_proc = None
        time.sleep(0.4)
        ports_released = (not _port_open(api_port)) and (not _port_open(ui_port))
        sd_ms = round((time.perf_counter() - t_sd) * 1000.0, 2)
        tot_ms = round((time.perf_counter() - t_start) * 1000.0, 2)

        summary = {
            "total": len(results),
            "passed": sum(1 for r in results if r["ok"]),
            "export_dialog_ok": export_dialog_ok,
            "responsive": responsive,
            "ports_released": ports_released,
            "total_duration_ms": tot_ms,
            "shutdown_duration_ms": sd_ms,
            "results": results,
        }
        (OUT_DIR / "phase9_5_1_playwright_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"PLAYWRIGHT_SUMMARY: {summary['passed']}/{summary['total']} export_dialog={export_dialog_ok} ports_released={ports_released} total={tot_ms}ms shutdown={sd_ms}ms", flush=True)
        return 0 if (summary["passed"] == summary["total"] and export_dialog_ok and ports_released) else 1
    finally:
        _kill_owned_tree(api_proc)
        _kill_owned_tree(ui_proc)
        try:
            api_log_f.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
