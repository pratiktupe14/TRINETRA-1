"""Playwright E2E Verification for Phase 9.12.1 interactive AR & Phase 9.13 Backup/DR.

Uses ephemeral ports, isolated temp SQLite DBs, Playwright API route forwarding,
chrome/msedge fallback, strict Windows tree-kill cleanup, and backend restart check.
Screenshots saved outside Git under artifacts/phase9_13_screenshots/.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
SHOTS = ROOT / "artifacts" / "phase9_13_screenshots"
SHOTS.mkdir(parents=True, exist_ok=True)
PY = str(ROOT / ".venv" / "Scripts" / "python.exe")


def _fp() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _wait_port(port: int, timeout: float = 45.0) -> bool:
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return True
        except OSError:
            time.sleep(0.3)
    return False


def _kill(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def _start_api(ap: int, env: dict[str, str], log_file) -> subprocess.Popen:
    cf = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    p = subprocess.Popen(
        [PY, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(ap), "--log-level", "warning"],
        cwd=str(ROOT), env=env, stdout=log_file, stderr=subprocess.STDOUT, creationflags=cf,
    )
    if not _wait_port(ap, 60.0):
        raise RuntimeError(f"API failed to bind port {ap}")
    for _ in range(80):
        try:
            if b"bdr-v3.13" in urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/backup-recovery/overview", timeout=2).read():
                return p
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("API overview did not become ready")


def _launch_browser(p):
    for kw in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    raise RuntimeError("No Playwright/Chrome/Edge browser executable available")


def _click_nav(page, label: str) -> None:
    page.get_by_role("button", name=label, exact=False).first.click()
    page.wait_for_timeout(550)


def main() -> int:
    t0 = time.perf_counter()
    ap, up = _fp(), _fp()
    console_errors: list[str] = []
    api_failures: list[str] = []
    pages_ok: dict[str, bool] = {}

    with tempfile.TemporaryDirectory(prefix="trinetra_pw913_") as td:
        tmp = Path(td)
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'}"
        env["TRINETRA_BDR_DB_PATH"] = str(tmp / "bdr_pw.sqlite")
        env["TRINETRA_AR_DB_PATH"] = str(tmp / "ar_pw.sqlite")
        env["TRINETRA_BDR_EXPORT_DIR"] = str(tmp / "exports")
        env["TRINETRA_LOCAL_AUTH_TOKEN"] = "pw_test_tok_913"
        cf = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        lf = (SHOTS / "api.log").open("w", encoding="utf-8")
        a_p = u_p = None
        persisted_backups = 0
        persisted_restores = 0
        try:
            a_p = _start_api(ap, env, lf)
            u_p = subprocess.Popen(
                ["npx.cmd", "vite", "preview", "--host", "127.0.0.1", "--port", str(up), "--strictPort"],
                cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=cf,
            )
            if not _wait_port(up, 40.0):
                raise RuntimeError(f"Vite preview failed to bind port {up}")

            with sync_playwright() as p:
                b = _launch_browser(p)
                c = b.new_context(viewport={"width": 1366, "height": 768})
                pg = c.new_page()
                pg.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)

                def _route(route):
                    u = route.request.url
                    if ("/api/v3/backup-recovery/" in u) or ("/api/v3/application-recovery/" in u):
                        t = f"http://127.0.0.1:{ap}/api/{u.split('/api/', 1)[1]}"
                        hdrs = {"Accept": "application/json", "Connection": "close"}
                        for hk in ("content-type", "x-trinetra-token"):
                            hv = route.request.headers.get(hk)
                            if hv:
                                hdrs[hk] = hv
                        try:
                            req = urllib.request.Request(t, data=route.request.post_data_buffer, method=route.request.method, headers=hdrs)
                            with urllib.request.urlopen(req, timeout=15) as r:
                                route.fulfill(status=r.status, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=r.read())
                        except urllib.error.HTTPError as he:
                            api_failures.append(f"{he.code} {u}")
                            route.fulfill(status=he.code, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=he.read())
                        except Exception as ex:
                            api_failures.append(f"502 {u}: {ex}")
                            route.fulfill(status=502, content_type="application/json", body=json.dumps({"detail": str(ex)}))
                    elif "/api/" in u:
                        route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body="{}")
                    else:
                        route.continue_()

                pg.route("**/*", _route)
                pg.add_init_script("window.sessionStorage.setItem('trinetra_operator_token', 'pw_test_tok_913');")
                pg.goto(f"http://127.0.0.1:{up}/", wait_until="domcontentloaded")
                pg.wait_for_timeout(1200)

                for nav_label, key, shot in [
                    ("Backup Command Centre", "bdr_overview", "01_bdr_overview.png"),
                    ("Sources & Repositories", "bdr_sources_repos", "02_bdr_sources_repos.png"),
                    ("Create Backup & History", "bdr_backup_ops", "03_bdr_backup_ops.png"),
                    ("Guardian Restore & Rollback", "bdr_restore", "04_bdr_restore.png"),
                    ("Retention & Capacity", "bdr_retention", "05_bdr_retention.png"),
                    ("Resilience & Digital Twin", "bdr_twin", "06_bdr_twin.png"),
                    ("BR01–BR40 Experiments", "bdr_experiments", "07_bdr_experiments.png"),
                    ("Audit & Redacted Exports", "bdr_audit", "08_bdr_audit.png"),
                ]:
                    _click_nav(pg, nav_label)
                    pages_ok[key] = True
                    pg.screenshot(path=str(SHOTS / shot), full_page=False)

                # Interactive Backup/DR workflow
                _click_nav(pg, "Sources & Repositories")
                pg.get_by_role("button", name="Register Disposable Source").click()
                pg.wait_for_timeout(700)

                _click_nav(pg, "Create Backup & History")
                pg.get_by_role("button", name="Create Backup", exact=True).click()
                pg.wait_for_timeout(900)
                pg.get_by_role("button", name="Mutate & Backup").click()
                pg.wait_for_timeout(900)
                pg.get_by_role("button", name="Request Restore").first.click()
                pg.wait_for_timeout(600)

                _click_nav(pg, "Guardian Restore & Rollback")
                pg.get_by_role("button", name="Approve").first.click()
                pg.wait_for_timeout(600)
                pg.get_by_role("button", name="Restore").first.click()
                pg.wait_for_timeout(800)
                pg.screenshot(path=str(SHOTS / "09_bdr_restored.png"), full_page=False)

                # Responsive viewports
                _click_nav(pg, "Backup Command Centre")
                for w, h in [(1920, 1080), (1366, 768), (1024, 768), (390, 844)]:
                    pg.set_viewport_size({"width": w, "height": h})
                    pg.wait_for_timeout(250)
                    pg.screenshot(path=str(SHOTS / f"10_vp_{w}x{h}.png"), full_page=False)

                b.close()

            # Restart backend & verify SQLite persistence
            _kill(a_p)
            a_p = _start_api(ap, env, lf)
            persisted_backups = len(json.loads(urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/backup-recovery/backups", timeout=5).read())["items"])
            persisted_restores = len(json.loads(urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/backup-recovery/restore-requests", timeout=5).read())["items"])
        finally:
            _kill(a_p)
            _kill(u_p)
            lf.close()

    ports_released = True
    for pt in (ap, up):
        try:
            with socket.create_connection(("127.0.0.1", pt), timeout=0.3):
                ports_released = False
        except OSError:
            pass

    summary = {
        "pages_verified": len(pages_ok),
        "pages": pages_ok,
        "persisted_backups_after_restart": persisted_backups,
        "persisted_restores_after_restart": persisted_restores,
        "console_errors": len(console_errors),
        "api_failures": len(api_failures),
        "ports_released": ports_released,
        "viewports": ["1920x1080", "1366x768", "1024x768", "390x844"],
        "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    print(json.dumps(summary, indent=2))
    out_p = Path(r"D:\TRINETRA\research\v3\phase9_13\manifests\playwright_summary.json")
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
