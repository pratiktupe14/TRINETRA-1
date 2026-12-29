"""Playwright clean-exit verification for all 24 TRINETRA v3.0 Phase 9.6 Identity pages."""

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
OUT_DIR = ROOT / "artifacts" / "phase9_6_screenshots"
OUT_DIR.mkdir(parents=True, exist_ok=True)

PAGES = [
    ("idi_command_centre", "Identity Command Centre"),
    ("idi_sources", "ID Source Registry"),
    ("idi_inventory", "Identity Inventory"),
    ("idi_profile_evidence", "ID Profile & Evidence"),
    ("idi_auth_activity", "Auth Activity"),
    ("idi_auth_history", "Auth History Explorer"),
    ("idi_sessions", "Session Intelligence"),
    ("idi_ueba", "UEBA Baselines"),
    ("idi_anomalies", "ID Anomalies"),
    ("idi_account_health", "Account Health Centre"),
    ("idi_priv_governance", "Privileged Governance"),
    ("idi_access_review", "Access Review"),
    ("idi_mfa_posture", "MFA Posture"),
    ("idi_risks", "Identity Risk"),
    ("idi_graph", "Identity Graph"),
    ("idi_timeline", "ID Timeline"),
    ("idi_endpoint_corr", "ID-Endpoint Corr"),
    ("idi_network_corr", "ID-Network Corr"),
    ("idi_detection_cov", "ID Detection Coverage"),
    ("idi_digital_twin", "Identity Digital Twin"),
    ("idi_replay_studio", "Auth Replay Studio"),
    ("idi_cyberheal", "ID CyberHeal Advisory"),
    ("idi_privacy_gov", "ID Privacy & Gov"),
    ("idi_audit_reports", "ID Audit & Reports"),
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
    if proc is None or proc.poll() is not None:
        return
    try:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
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
    t0 = time.perf_counter()
    api_port = _free_port()
    ui_port = _free_port()
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'}"
    env["TRINETRA_DATASET_ROOT"] = r"D:\TRINETRA\dataset"
    api_log_f = (OUT_DIR / "api_server.log").open("w", encoding="utf-8")
    cflags = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    api_proc = ui_proc = None

    try:
        api_proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(api_port), "--log-level", "warning"], cwd=str(ROOT), env=env, stdout=api_log_f, stderr=subprocess.STDOUT, creationflags=cflags)
        ui_proc = subprocess.Popen(["npx.cmd", "vite", "preview", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"], cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=cflags)
        if not _wait_port(api_port, 60) or not _wait_port(ui_port, 40):
            return 2

        ready = False
        for _ in range(90):
            if api_proc.poll() is not None:
                return 3
            try:
                b = urllib.request.urlopen(f"http://127.0.0.1:{api_port}/api/v3/identity-intelligence/overview", timeout=2).read()
                if b"identity-v3.0" in b:
                    ready = True
                    break
            except Exception:
                time.sleep(0.5)
        if not ready:
            return 3

        results = []
        with sync_playwright() as p:
            browser = context = page = None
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
                    if "/api/v3/identity-intelligence/" in url:
                        suffix = url.split("/api/", 1)[1]
                        target = f"http://127.0.0.1:{api_port}/api/{suffix}"
                        try:
                            req = urllib.request.Request(target, method=route.request.method, headers={"Accept": "application/json", "Connection": "close"})
                            with urllib.request.urlopen(req, timeout=8) as r:
                                route.fulfill(status=r.status, content_type=r.headers.get("Content-Type", "application/json"), headers={"access-control-allow-origin": "*"}, body=r.read())
                        except urllib.error.HTTPError as he:
                            route.fulfill(status=he.code, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=he.read())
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
                        page.wait_for_timeout(200)
                        if page.locator('[role="dialog"]').count() > 0:
                            page.locator('[role="dialog"] button').filter(has_text="Cancel").first.click()
                            page.wait_for_timeout(200)
                    btn = page.get_by_role("button", name=label, exact=True).last
                    btn.scroll_into_view_if_needed(timeout=10000)
                    btn.click(timeout=10000)
                    page.wait_for_timeout(550)
                    text = page.locator("main").inner_text(timeout=10000) if page.locator("main").count() else page.inner_text("body")
                    if idx in (1, 2, 11, 15, 20, 22):
                        page.screenshot(path=str(OUT_DIR / f"{idx:02d}_{pid}.png"), full_page=False)
                    new_c = [e for e in c_errs[cs:] if "ws://" not in e.lower() and "websocket" not in e.lower() and "err_connection_refused" not in e.lower()]
                    new_p = p_errs[ps:]
                    ok = (len(text.strip()) > 60) and len(new_c) == 0 and len(new_p) == 0
                    results.append({"id": pid, "ok": ok, "chars": len(text.strip()), "c_err": len(new_c), "p_err": len(new_p)})
                    print(f"[{idx:02d}/24] {pid}: ok={ok} chars={len(text.strip())} c_err={len(new_c)} p_err={len(new_p)}", flush=True)
            finally:
                if page:
                    try: page.unroute_all(behavior="ignoreErrors"); page.close()
                    except Exception: pass
                if context:
                    try: context.close()
                    except Exception: pass
                if browser:
                    try: browser.close()
                    except Exception: pass

        t_sd = time.perf_counter()
        _kill_owned_tree(api_proc); _kill_owned_tree(ui_proc)
        api_proc = ui_proc = None
        time.sleep(0.4)
        ports_ok = (not _port_open(api_port)) and (not _port_open(ui_port))
        sd_ms = round((time.perf_counter() - t_sd) * 1000.0, 2)
        tot_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        summary = {"total": len(results), "passed": sum(1 for r in results if r["ok"]), "ports_released": ports_ok, "total_ms": tot_ms, "shutdown_ms": sd_ms, "results": results}
        (OUT_DIR / "phase9_6_playwright_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(f"PLAYWRIGHT_SUMMARY: {summary['passed']}/{summary['total']} ports_released={ports_ok} total={tot_ms}ms shutdown={sd_ms}ms", flush=True)
        return 0 if (summary["passed"] == summary["total"] and ports_ok) else 1
    finally:
        _kill_owned_tree(api_proc); _kill_owned_tree(ui_proc)
        try: api_log_f.close()
        except Exception: pass


if __name__ == "__main__":
    raise SystemExit(main())
