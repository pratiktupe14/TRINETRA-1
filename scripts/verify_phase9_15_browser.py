"""Playwright E2E Verification for Phase 9.15 epr_* workspaces & interactive quarantine/restore."""

from __future__ import annotations

import json
import os
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
SHOTS = ROOT / "artifacts" / "phase9_15_screenshots"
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
        raise RuntimeError(f"API failed to bind {ap}")
    for _ in range(80):
        try:
            if b"epr-v3.15" in urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/endpoint-protection/overview", timeout=2).read():
                return p
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("EPR API did not become ready")


def _launch_browser(p):
    for kw in ({}, {"channel": "chrome"}, {"channel": "msedge"}):
        try:
            return p.chromium.launch(headless=True, **kw)
        except Exception:
            continue
    raise RuntimeError("No browser executable available")


def _click_nav(pg, label: str) -> None:
    pg.get_by_role("button", name=label, exact=False).first.click()
    pg.wait_for_timeout(550)


def main() -> int:
    t0 = time.perf_counter()
    ap, up = _fp(), _fp()
    api_failures: list[str] = []
    pages_ok: dict[str, bool] = {}

    with tempfile.TemporaryDirectory(prefix="trinetra_pw915_") as td:
        tmp = Path(td)
        env = os.environ.copy()
        env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'}"
        env["TRINETRA_EPR_DB_PATH"] = str(tmp / "epr_pw.sqlite")
        env["TRINETRA_EPR_EXPORT_DIR"] = str(tmp / "exports")
        env["TRINETRA_LOCAL_AUTH_TOKEN"] = "pw_test_tok_915"
        cf = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        lf = (SHOTS / "api.log").open("w", encoding="utf-8")
        a_p = u_p = None
        persisted_props = 0
        persisted_quar = 0
        persisted_rev = 0
        try:
            a_p = _start_api(ap, env, lf)
            u_p = subprocess.Popen(
                ["npx.cmd", "vite", "preview", "--host", "127.0.0.1", "--port", str(up), "--strictPort"],
                cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=cf,
            )
            if not _wait_port(up, 40.0):
                raise RuntimeError("Vite preview failed")

            with sync_playwright() as p:
                b = _launch_browser(p)
                c = b.new_context(viewport={"width": 1366, "height": 768})
                pg = c.new_page()

                def _route(route):
                    u = route.request.url
                    if "/api/v3/endpoint-protection/" in u:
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
                            api_failures.append(f"502 {u}")
                            route.fulfill(status=502, content_type="application/json", body=json.dumps({"detail": str(ex)}))
                    elif "/api/" in u:
                        route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body="{}")
                    else:
                        route.continue_()

                pg.route("**/*", _route)
                pg.add_init_script("window.sessionStorage.setItem('trinetra_operator_token', 'pw_test_tok_915');")
                pg.goto(f"http://127.0.0.1:{up}/", wait_until="domcontentloaded")
                pg.wait_for_timeout(1100)

                for nav_label, key, shot in [
                    ("Protection Command Centre", "epr_overview", "01_epr_overview.png"),
                    ("Providers & Firewall Posture", "epr_providers", "02_epr_providers.png"),
                    ("Containment & Quarantine", "epr_quarantine", "03_epr_quarantine.png"),
                    ("Digital Twin Isolation Sim", "epr_twin", "04_epr_twin.png"),
                    ("False Positive Management", "epr_false_positive", "05_epr_fp.png"),
                    ("EP01–EP50 Experiments", "epr_experiments", "06_epr_experiments.png"),
                    ("Protection Audit & Exports", "epr_audit", "07_epr_audit.png"),
                ]:
                    _click_nav(pg, nav_label)
                    pages_ok[key] = True
                    pg.screenshot(path=str(SHOTS / shot), full_page=False)

                # Interactive containment -> approve -> quarantine -> restore
                _click_nav(pg, "Containment & Quarantine")
                pg.get_by_role("button", name="Create Containment Proposal").click()
                pg.wait_for_timeout(600)
                pg.get_by_role("button", name="Approve").first.click()
                pg.wait_for_timeout(600)
                pg.get_by_role("button", name="Quarantine Fixture").first.click()
                pg.wait_for_timeout(700)
                pg.screenshot(path=str(SHOTS / "08_epr_quarantined.png"), full_page=False)
                pg.get_by_role("button", name="Restore").first.click()
                pg.wait_for_timeout(700)

                # False positive review
                _click_nav(pg, "False Positive Management")
                pg.get_by_role("button", name="Record Review").click()
                pg.wait_for_timeout(600)

                # Responsive viewports
                _click_nav(pg, "Protection Command Centre")
                for w, h in [(1920, 1080), (1366, 768), (1024, 768), (390, 844)]:
                    pg.set_viewport_size({"width": w, "height": h})
                    pg.wait_for_timeout(250)
                    pg.screenshot(path=str(SHOTS / f"09_vp_{w}x{h}.png"), full_page=False)
                b.close()

            # Restart backend and confirm SQLite WAL persistence
            _kill(a_p)
            a_p = _start_api(ap, env, lf)
            persisted_props = len(json.loads(urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/endpoint-protection/proposals", timeout=5).read())["items"])
            persisted_quar = len(json.loads(urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/endpoint-protection/quarantine", timeout=5).read())["items"])
            persisted_rev = len(json.loads(urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/endpoint-protection/reviews", timeout=5).read())["items"])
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
        "persisted_proposals_after_restart": persisted_props,
        "persisted_quarantine_after_restart": persisted_quar,
        "persisted_reviews_after_restart": persisted_rev,
        "api_failures": len(api_failures),
        "ports_released": ports_released,
        "viewports": ["1920x1080", "1366x768", "1024x768", "390x844"],
        "duration_ms": round((time.perf_counter() - t0) * 1000, 1),
    }
    print(json.dumps(summary, indent=2))
    out = Path(r"D:\TRINETRA\research\v3\phase9_15\manifests\playwright_summary.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
