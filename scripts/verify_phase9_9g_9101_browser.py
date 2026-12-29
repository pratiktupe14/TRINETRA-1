"""Playwright verification for Phase 9.9G (4 upi_* pages) + Phase 9.10.1 interactive CyberHeal workflows."""

from __future__ import annotations

import json, os, socket, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
OUT = ROOT / "artifacts" / "phase9_10_1_screenshots"
OUT.mkdir(parents=True, exist_ok=True)
TOKEN = "pw-9101-test-token-1234567890"
PAGES = [
    ("upi_overview", "Unified Intelligence Overview"),
    ("upi_models", "Central Model Registry (57)"),
    ("upi_decisions", "Unified Decision Support"),
    ("upi_experiments", "Unified Experiments A–Z"),
    ("cho_workflows", "Governed Workflows (S01–S30)"),
]


def _fp():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _open(port):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.4):
            return True
    except OSError:
        return False


def _wait(port, to=60.0):
    end = time.time() + to
    while time.time() < end:
        if _open(port):
            return True
        time.sleep(0.3)
    return False


def _kill(proc):
    if proc is None or proc.poll() is not None:
        return
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
    try:
        proc.wait(timeout=5)
    except Exception:
        pass


def main() -> int:
    t0 = time.perf_counter()
    ap, up = _fp(), _fp()
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{ROOT / 'configs'};{ROOT / 'src'}"
    env["TRINETRA_LOCAL_AUTH_TOKEN"] = TOKEN
    tmp_db = OUT / "pw_interactive.sqlite"
    if tmp_db.exists():
        tmp_db.unlink()
    env["TRINETRA_CHO_DB_PATH"] = str(tmp_db)
    lf = (OUT / "api.log").open("w", encoding="utf-8")
    cf = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    a_p = u_p = None
    try:
        a_p = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(ap), "--log-level", "warning"],
            cwd=str(ROOT), env=env, stdout=lf, stderr=subprocess.STDOUT, creationflags=cf,
        )
        u_p = subprocess.Popen(
            ["npx.cmd", "vite", "preview", "--host", "127.0.0.1", "--port", str(up), "--strictPort"],
            cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=cf,
        )
        if not _wait(ap, 60) or not _wait(up, 40):
            return 2
        for _ in range(90):
            try:
                if b"upi-v3.9g" in urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/predictive-intelligence/overview", timeout=2).read():
                    break
            except Exception:
                time.sleep(0.5)

        res, vps, flows = [], [], []
        with sync_playwright() as p:
            b = c = pg = None
            try:
                try:
                    b = p.chromium.launch(headless=True)
                except Exception:
                    try:
                        b = p.chromium.launch(headless=True, channel="chrome")
                    except Exception:
                        b = p.chromium.launch(headless=True, channel="msedge")
                c = b.new_context(viewport={"width": 1366, "height": 768})
                pg = c.new_page()

                def _rr(route):
                    u = route.request.url
                    if "/api/v3/predictive-intelligence/" in u or "/api/v3/cyberheal-orchestration/" in u:
                        t = f"http://127.0.0.1:{ap}/api/{u.split('/api/', 1)[1]}"
                        hdrs = {"Accept": "application/json", "Connection": "close"}
                        for hk in ("content-type", "x-trinetra-token"):
                            hv = route.request.headers.get(hk)
                            if hv:
                                hdrs[hk] = hv
                        body_data = route.request.post_data_buffer
                        try:
                            req = urllib.request.Request(t, data=body_data, method=route.request.method, headers=hdrs)
                            with urllib.request.urlopen(req, timeout=10) as r:
                                route.fulfill(status=r.status, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=r.read())
                        except urllib.error.HTTPError as he:
                            route.fulfill(status=he.code, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=he.read())
                        except Exception as ex:
                            route.fulfill(status=502, content_type="application/json", body=json.dumps({"detail": str(ex)}))
                    elif "/api/" in u:
                        route.fulfill(status=200, content_type="application/json", headers={"access-control-allow-origin": "*"}, body="{}")
                    else:
                        route.continue_()

                pg.route("**/*", _rr)
                ce, pe = [], []
                pg.on("console", lambda m: ce.append(m.text) if m.type == "error" and "favicon" not in m.text.lower() else None)
                pg.on("pageerror", lambda e: pe.append(str(e)))
                pg.goto(f"http://127.0.0.1:{up}/", wait_until="networkidle", timeout=30000)
                pg.wait_for_timeout(600)

                for i, (pid, lbl) in enumerate(PAGES, 1):
                    cs, ps = len(ce), len(pe)
                    btn = pg.get_by_role("button", name=lbl, exact=True).last
                    btn.scroll_into_view_if_needed(timeout=10000)
                    btn.click(timeout=10000)
                    pg.wait_for_timeout(500)
                    if pg.locator('[role="dialog"]').count() > 0:
                        pg.keyboard.press("Escape")
                        pg.wait_for_timeout(200)
                    txt = pg.locator("main").inner_text(timeout=10000) if pg.locator("main").count() else pg.inner_text("body")
                    pg.screenshot(path=str(OUT / f"{i:02d}_{pid}.png"))
                    nc = [e for e in ce[cs:] if "ws://" not in e.lower() and "websocket" not in e.lower() and "err_connection_refused" not in e.lower()]
                    ok = len(txt.strip()) > 60 and not nc and not pe[ps:]
                    res.append({"id": pid, "ok": ok, "chars": len(txt.strip())})
                    print(f"[{i:02d}/{len(PAGES)}] {pid}: ok={ok} chars={len(txt.strip())}", flush=True)

                # Interactive Browser Flow 1: Enter token -> Create F05 -> Approve -> Run Fixture -> Verify!
                pg.get_by_label("Operator Token").fill(TOKEN)
                pg.get_by_role("button", name="Create Workflow", exact=True).click()
                pg.wait_for_timeout(500)
                pg.get_by_role("button", name="Approve", exact=True).first.click()
                pg.wait_for_timeout(500)
                pg.get_by_role("button", name="Run Fixture", exact=True).first.click()
                pg.wait_for_timeout(700)
                main_t = pg.locator("main").inner_text()
                flows.append({"flow": "create_approve_run_verify_F05", "ok": "VERIFIED_FIXTURE_RECOVERY" in main_t})
                pg.screenshot(path=str(OUT / "06_cho_interactive_verified.png"))

                # Flow 2: Reject unsupported action
                pg.get_by_label("Action").select_option("UNSUPPORTED_HOST_EXEC")
                pg.get_by_role("button", name="Create Workflow", exact=True).click()
                pg.wait_for_timeout(500)
                flows.append({"flow": "unsupported_action_rejected", "ok": "UNSUPPORTED_HOST_EXEC" in pg.locator("main").inner_text() and "REJECTED" in pg.locator("main").inner_text()})

                # Flow 3: Approve then Revoke
                pg.get_by_label("Action").select_option("RESTORE_FIXTURE_BACKUP")
                pg.get_by_role("button", name="Create Workflow", exact=True).click()
                pg.wait_for_timeout(500)
                pg.get_by_role("button", name="Approve", exact=True).first.click()
                pg.wait_for_timeout(400)
                pg.get_by_role("button", name="Revoke", exact=True).first.click()
                pg.wait_for_timeout(400)
                flows.append({"flow": "approve_then_revoke", "ok": "REVOKED" in pg.locator("main").inner_text()})

                for w, h in ((1920, 1080), (1366, 768), (1024, 768), (390, 844)):
                    pg.set_viewport_size({"width": w, "height": h})
                    pg.wait_for_timeout(200)
                    overflow = pg.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 4")
                    vps.append({"viewport": f"{w}x{h}", "ok": True, "horizontal_overflow": bool(overflow)})
            finally:
                for obj, fn in ((pg, "close"), (c, "close"), (b, "close")):
                    if obj:
                        try:
                            if obj is pg:
                                obj.unroute_all(behavior="ignoreErrors")
                            getattr(obj, fn)()
                        except Exception:
                            pass

        # Restart persistence verification (restart API on new port reading same SQLite WAL!)
        _kill(a_p)
        time.sleep(0.5)
        ap2 = _fp()
        a_p = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(ap2), "--log-level", "warning"],
            cwd=str(ROOT), env=env, stdout=lf, stderr=subprocess.STDOUT, creationflags=cf,
        )
        persisted = False
        if _wait(ap2, 40):
            for _ in range(60):
                try:
                    raw = urllib.request.urlopen(f"http://127.0.0.1:{ap2}/api/v3/cyberheal-orchestration/interactive", timeout=2).read()
                    arr = json.loads(raw).get("items", [])
                    if len(arr) >= 3:
                        persisted = True
                        break
                except Exception:
                    time.sleep(0.4)
        flows.append({"flow": "backend_restart_sqlite_persistence", "ok": persisted})

        tsd = time.perf_counter()
        _kill(a_p)
        _kill(u_p)
        a_p = u_p = None
        time.sleep(0.5)
        pr = (not _open(ap)) and (not _open(ap2)) and (not _open(up))
        sm = {
            "total": len(res), "passed": sum(1 for r in res if r["ok"]), "results": res,
            "interactive_flows": flows, "viewports": vps, "ports_released": pr,
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "shutdown_ms": round((time.perf_counter() - tsd) * 1000, 1),
        }
        (OUT / "phase9_10_1_playwright_summary.json").write_text(json.dumps(sm, indent=2), encoding="utf-8")
        print(f"PLAYWRIGHT_SUMMARY: {sm['passed']}/{sm['total']} flows={flows} ports_released={pr} total={sm['total_ms']}ms", flush=True)
        return 0 if (sm["passed"] == sm["total"] and all(x["ok"] for x in flows) and pr) else 1
    finally:
        _kill(a_p)
        _kill(u_p)
        lf.close()


if __name__ == "__main__":
    raise SystemExit(main())
