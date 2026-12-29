"""Playwright clean-exit verification for Phase 9.9E pwm_* pages across 4 viewports."""

from __future__ import annotations

import json, os, socket, subprocess, sys, time, urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(r"D:\TRINETRA\TRINETRA-main")
OUT = ROOT / "artifacts" / "phase9_9e_screenshots"
OUT.mkdir(parents=True, exist_ok=True)
PAGES = [
    ("pwm_overview", "Predictive Research Overview"),
    ("pwm_neural_readiness", "Neural World Model Lab"),
    ("pwm_early_warning", "Early Warning Evaluation"),
    ("pwm_uncertainty", "Uncertainty & Calibration"),
    ("pwm_attribution", "State-Delta Attribution"),
    ("pwm_digital_twin", "Predictive Digital Twin"),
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
                if b"9.9E" in urllib.request.urlopen(f"http://127.0.0.1:{ap}/api/v3/predictive-world-model/phase9-9e/summary", timeout=2).read():
                    break
            except Exception:
                time.sleep(0.5)
        res, vps = [], []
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
                    if "/api/v3/predictive-world-model/" in u:
                        t = f"http://127.0.0.1:{ap}/api/{u.split('/api/', 1)[1]}"
                        try:
                            with urllib.request.urlopen(urllib.request.Request(t, method=route.request.method, headers={"Accept": "application/json", "Connection": "close"}), timeout=8) as r:
                                route.fulfill(status=r.status, content_type="application/json", headers={"access-control-allow-origin": "*"}, body=r.read())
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
                    res.append({"id": pid, "ok": ok, "chars": len(txt.strip()), "console_errors": nc[:3], "page_errors": pe[ps:][:3]})
                    print(f"[{i:02d}/{len(PAGES)}] {pid}: ok={ok} chars={len(txt.strip())}", flush=True)

                pg.get_by_role("button", name="Early Warning Evaluation", exact=True).last.click(timeout=10000)
                for w, h in ((1920, 1080), (1366, 768), (1024, 768), (390, 844)):
                    pg.set_viewport_size({"width": w, "height": h})
                    pg.wait_for_timeout(200)
                    body_txt = pg.inner_text("body") if w < 600 else pg.locator("main").inner_text(timeout=5000)
                    overflow = pg.evaluate("() => document.documentElement.scrollWidth > document.documentElement.clientWidth + 4")
                    vps.append({"viewport": f"{w}x{h}", "ok": len(body_txt.strip()) > 60, "horizontal_overflow": bool(overflow)})
            finally:
                for obj, fn in ((pg, "close"), (c, "close"), (b, "close")):
                    if obj:
                        try:
                            if obj is pg:
                                obj.unroute_all(behavior="ignoreErrors")
                            getattr(obj, fn)()
                        except Exception:
                            pass
        tsd = time.perf_counter()
        _kill(a_p)
        _kill(u_p)
        a_p = u_p = None
        time.sleep(0.5)
        pr = (not _open(ap)) and (not _open(up))
        sm = {
            "total": len(res),
            "passed": sum(1 for r in res if r["ok"]),
            "results": res,
            "viewports": vps,
            "ports_released": pr,
            "total_ms": round((time.perf_counter() - t0) * 1000, 1),
            "shutdown_ms": round((time.perf_counter() - tsd) * 1000, 1),
        }
        (OUT / "phase9_9e_playwright_summary.json").write_text(json.dumps(sm, indent=2), encoding="utf-8")
        print(f"PLAYWRIGHT_SUMMARY: {sm['passed']}/{sm['total']} vps={vps} ports_released={pr} total={sm['total_ms']}ms shutdown={sm['shutdown_ms']}ms", flush=True)
        return 0 if (sm["passed"] == sm["total"] and pr and all(v["ok"] for v in vps)) else 1
    finally:
        _kill(a_p)
        _kill(u_p)
        lf.close()


if __name__ == "__main__":
    raise SystemExit(main())
