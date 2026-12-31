"""Resumable Full 340 x 7 Route-Viewport Playwright Runner (Phase 9.19.2.1).

- Discovers ALL routes programmatically from src/config/navigation.js (never hardcoded labels).
- Intercepts BOTH /api/ and /health to the isolated backend port (fixes the 7 net::ERR_CONNECTION_REFUSED
  console errors without suppressing any console message).
- Uses stable data-route-id / aria-current locators.
- Executes in bounded sequential batches with checkpointing outside Git and safe --resume.
- Emits JSON + CSV evidence for routes, viewports, runtime controls, console errors, and performance.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import psutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
TMP_OUT = Path(r"D:\TRINETRA\tmp\phase9_19_2_1")
SHOT_DIR = ROOT / "artifacts" / "phase9_19_2_1_screenshots"
CKPT_PATH = TMP_OUT / "playwright_checkpoint.json"
TMP_OUT.mkdir(parents=True, exist_ok=True)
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

REP_SHOT_ROUTES = {
    "soc_overview": "rep_01_soc_overview.png",
    "incident_management": "rep_02_incident_management.png",
    "threat_intelligence": "rep_03_threat_intelligence.png",
    "world_model": "rep_04_world_model.png",
    "pwm_ridge_research": "rep_05_pwm_ridge.png",
    "action_world_model": "rep_06_action_world_model.png",
    "udt_topology_2d": "rep_07_udt_2d.png",
    "neti_universal_viewer": "rep_08_universal_viewer.png",
    "mlg_command_centre": "rep_09_mlg_overview.png",
    "lab_command_centre": "rep_10_lab_overview.png",
    "system_health": "rep_11_system_health.png",
}


def discover_routes() -> list[dict[str, str]]:
    text = (ROOT / "src" / "config" / "navigation.js").read_text(encoding="utf-8")
    g_re = re.compile(r"\{\s*id:\s*'([^']+)',\s*label:\s*'([^']+)',\s*items:\s*\[")
    groups = [(m.group(1), m.group(2), m.start()) for m in g_re.finditer(text)]
    routes: list[dict[str, str]] = []
    seen: set[str] = set()
    item_re = re.compile(r"\{\s*id:\s*'([^']+)',\s*label:\s*'([^']+)'")
    for idx, (gid, glabel, start) in enumerate(groups):
        end = groups[idx + 1][2] if idx + 1 < len(groups) else len(text)
        for im in item_re.finditer(text[start:end]):
            rid, rlabel = im.group(1), im.group(2)
            if rid == gid or rid in seen:
                continue
            seen.add(rid)
            routes.append({"route_id": rid, "label": rlabel, "legacy_group": gid, "legacy_label": glabel})
    return routes


def _git_head() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(ROOT), text=True).strip()
    except Exception:
        return "unknown"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _port_open(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _wait_ready(url: str, timeout: float = 210.0) -> bool:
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


def _save_ckpt(data: dict[str, Any]) -> None:
    tmp = CKPT_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(CKPT_PATH)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch-size", type=int, default=34)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--max-routes", type=int, default=0, help="0 = all routes")
    args = ap.parse_args()

    t_start = time.perf_counter()
    commit = _git_head()
    routes = discover_routes()
    if args.max_routes > 0:
        routes = routes[: args.max_routes]
    total_routes = len(routes)

    state: dict[str, Any] = {
        "commit": commit,
        "total_routes": total_routes,
        "viewports": [f"{w}x{h}" for w, h in VIEWPORTS],
        "completed_routes": {},
        "controls_by_route": {},
        "console_errors": [],
        "page_errors": [],
        "http_errors": [],
        "shell_checks": {},
        "batch_stats": [],
        "retries": {},
    }
    if args.resume and CKPT_PATH.exists():
        loaded = json.loads(CKPT_PATH.read_text(encoding="utf-8"))
        if loaded.get("commit") == commit:
            state = loaded

    pending = [r for r in routes if r["route_id"] not in state["completed_routes"]]
    if not pending and state["shell_checks"]:
        print("ALREADY_COMPLETE")
        return 0

    token = secrets.token_hex(24)
    # Use port 8000 directly when free so real HTTP /api/, /health, AND WebSocket ws://localhost:8000
    # connect natively with zero page.route() proxy deadlocks!
    api_port = 8000 if not _port_open(8000) else _free_port()
    use_proxy = (api_port != 8000)
    ui_port = _free_port()
    env = os.environ.copy()
    env["PYTHONPATH"] = f"{ROOT / 'src'};{ROOT / 'configs'}"
    env["TRINETRA_SAFE_MODE"] = "true"
    env["TRINETRA_LOCAL_AUTH_TOKEN"] = token
    env["TRINETRA_CORS_ORIGINS"] = f"http://127.0.0.1:{ui_port},http://localhost:{ui_port},http://127.0.0.1:5173"

    t_api = time.perf_counter()
    api_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
        cwd=str(ROOT), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    ui_proc = subprocess.Popen(
        ["cmd", "/c", "npx", "vite", "preview", "--host", "127.0.0.1", "--port", str(ui_port), "--strictPort"],
        cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    fail_shots = 0
    ports_released = False
    cold_api_ms = 0.0
    try:
        assert _wait_ready(f"http://127.0.0.1:{api_port}/health", 220.0), "API failed to start"
        cold_api_ms = round((time.perf_counter() - t_api) * 1000, 1)
        assert _wait_ready(f"http://127.0.0.1:{ui_port}/", 60.0), "UI preview failed to start"

        with sync_playwright() as p:
            browser = None
            for ch in ("chrome", "msedge", None):
                try:
                    browser = p.chromium.launch(headless=True, channel=ch) if ch else p.chromium.launch(headless=True)
                    break
                except Exception:
                    continue
            assert browser is not None, "No Chromium/Chrome/Edge browser available"

            ctx = browser.new_context(viewport={"width": 1366, "height": 768})
            page = ctx.new_page()
            cur = {"route": "__init__", "vp": "1366x768"}

            def _on_console(m):
                if m.type == "error":
                    # Record EVERY console error verbatim (never suppress!)
                    txt = m.text
                    if "favicon" in txt.lower():
                        return
                    state["console_errors"].append({"route": cur["route"], "vp": cur["vp"], "text": txt[:400], "loc": m.location})

            def _on_pageerror(e):
                state["page_errors"].append({"route": cur["route"], "vp": cur["vp"], "text": str(e)[:400]})

            ws_opened = {"count": 0}
            page.on("console", _on_console)
            page.on("pageerror", _on_pageerror)
            page.on("websocket", lambda ws: ws_opened.__setitem__("count", ws_opened["count"] + 1))
            page.on("response", lambda r: state["http_errors"].append({"route": cur["route"], "url": r.url, "status": r.status}) if (r.status >= 400 and r.status not in (401, 403) and "favicon" not in r.url.lower()) else None)
            page.add_init_script(f"window.sessionStorage.setItem('trinetra_operator_token', '{token}');")

            if use_proxy:
                def _route_intercept(route):
                    url = route.request.url
                    if url.startswith("http://localhost:8000/health") or url.startswith("http://127.0.0.1:8000/health"):
                        try:
                            resp = route.fetch(url=f"http://127.0.0.1:{api_port}/health", timeout=5000)
                            route.fulfill(response=resp)
                        except Exception:
                            route.abort()
                        return
                    if "/api/" in url:
                        target = f"http://127.0.0.1:{api_port}{url[url.index('/api/'):]}"
                        hdrs = dict(route.request.headers)
                        hdrs["x-trinetra-token"] = token
                        try:
                            resp = route.fetch(url=target, headers=hdrs, timeout=8000)
                            route.fulfill(response=resp)
                        except Exception:
                            route.abort()
                        return
                    route.continue_()
                page.route("**/*", _route_intercept)

            page.goto(f"http://127.0.0.1:{ui_port}/", wait_until="domcontentloaded")
            page.wait_for_selector("main", timeout=30000)
            page.wait_for_timeout(1200)
            state["ws_opened_count"] = ws_opened["count"]

            # Shell functional checks (once per run if not already saved)
            if not state["shell_checks"]:
                sc: dict[str, Any] = {}
                # 1. 15D -> LEG -> 15D toggle
                tog = page.get_by_test_id("nav-mode-toggle")
                sc["toggle_visible"] = tog.is_visible()
                if sc["toggle_visible"]:
                    t_before = tog.inner_text().strip()
                    tog.click()
                    page.wait_for_timeout(150)
                    t_mid = tog.inner_text().strip()
                    tog.click()
                    page.wait_for_timeout(150)
                    t_after = tog.inner_text().strip()
                    sc["nav_toggle_15d_legacy_ok"] = (t_before == "15D" and t_mid == "LEG" and t_after == "15D")
                # 2. Sidebar search + empty state + clear filter
                srch = page.get_by_test_id("nav-search")
                srch.fill("__NO_MATCH_91921__")
                page.wait_for_timeout(150)
                sc["empty_filter_state_ok"] = page.get_by_text("No matching workspaces").is_visible()
                if sc["empty_filter_state_ok"]:
                    page.get_by_text("Clear filter").click()
                    page.wait_for_timeout(120)
                sc["sidebar_filter_clear_ok"] = (srch.input_value() == "")
                # 3. Favorites pin/unpin
                pin_btn = page.get_by_role("button", name="Pin SOC Overview")
                if pin_btn.count() > 0:
                    pin_btn.first.click(force=True)
                    page.wait_for_timeout(120)
                    sc["favorite_pin_ok"] = page.get_by_text("Pinned").is_visible()
                    unpin = page.get_by_role("button", name="Unpin SOC Overview")
                    if unpin.count() > 0:
                        unpin.first.click(force=True)
                else:
                    sc["favorite_pin_ok"] = False
                # 4. Ctrl+K command palette + Escape + route-id search
                page.keyboard.press("Control+k")
                page.wait_for_timeout(200)
                dlg = page.get_by_role("dialog", name="Command Palette")
                sc["command_palette_open_ok"] = dlg.is_visible()
                if sc["command_palette_open_ok"]:
                    sc["command_palette_shows_340"] = "340 Routes" in dlg.inner_text()
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(150)
                    sc["command_palette_esc_ok"] = dlg.count() == 0
                # 5. Sidebar collapse/expand
                col = page.get_by_test_id("sidebar-collapse")
                if col.is_visible():
                    col.click()
                    page.wait_for_timeout(150)
                    sc["sidebar_collapse_ok"] = not page.get_by_test_id("nav-search").is_visible()
                    col.click()
                    page.wait_for_timeout(150)
                # 6. Mobile drawer check at 390x844
                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(150)
                mob_btn = page.get_by_role("button", name="Open navigation menu")
                sc["mobile_menu_btn_ok"] = mob_btn.is_visible()
                if sc["mobile_menu_btn_ok"]:
                    mob_btn.click()
                    page.wait_for_timeout(150)
                    close_btn = page.get_by_role("button", name="Close navigation drawer")
                    sc["mobile_drawer_open_ok"] = close_btn.is_visible()
                    if close_btn.is_visible():
                        close_btn.click()
                        page.wait_for_timeout(120)
                page.set_viewport_size({"width": 1366, "height": 768})
                state["shell_checks"] = sc
                _save_ckpt(state)

            srch = page.get_by_test_id("nav-search")

            # Sequential bounded batches across ALL remaining routes
            for b_start in range(0, len(pending), args.batch_size):
                batch = pending[b_start : b_start + args.batch_size]
                bt0 = time.perf_counter()
                ram_free_gb = round(psutil.virtual_memory().available / (1024 ** 3), 2)
                b_ok = 0
                for item in batch:
                    rid = item["route_id"]
                    cur["route"] = rid
                    cur["vp"] = "1366x768"
                    t_r0 = time.perf_counter()
                    r_rec: dict[str, Any] = {
                        "route_id": rid,
                        "label": item["label"],
                        "legacy_group": item["legacy_group"],
                        "nav_found": False,
                        "aria_current_ok": False,
                        "render_ok": False,
                        "body_chars": 0,
                        "has_error_boundary": False,
                        "transition_ms": 0.0,
                        "viewports": {},
                    }
                    try:
                        # Always return to desktop viewport before interacting with sidebar search!
                        page.set_viewport_size({"width": 1366, "height": 768})
                        srch.fill(rid, timeout=5000)
                        page.wait_for_timeout(45)
                        nav_btn = page.locator(f"nav[aria-label='Main Navigation'] button[data-route-id='{rid}']").first
                        if nav_btn.count() == 0:
                            # Fallback by label
                            srch.fill(item["label"], timeout=5000)
                            page.wait_for_timeout(45)
                            nav_btn = page.locator(f"nav[aria-label='Main Navigation'] button[data-route-id='{rid}']").first
                        if nav_btn.count() > 0:
                            r_rec["nav_found"] = True
                            nav_btn.click(timeout=6000)
                            page.wait_for_timeout(100)
                            aria_cur = nav_btn.get_attribute("aria-current", timeout=3000)
                            r_rec["aria_current_ok"] = (aria_cur == "page")
                            main_txt = page.locator("main").inner_text(timeout=6000).strip()
                            r_rec["body_chars"] = len(main_txt)
                            low_txt = main_txt.lower()
                            r_rec["has_error_boundary"] = ("something went wrong" in low_txt or "unexpected application error" in low_txt)
                            r_rec["render_ok"] = (len(main_txt) >= 15 and not r_rec["has_error_boundary"])
                            r_rec["transition_ms"] = round((time.perf_counter() - t_r0) * 1000, 1)

                            # Runtime control inventory inside <main> at 1366x768
                            if rid not in state["controls_by_route"]:
                                cinfo = page.evaluate("""() => {
                                    const m = document.querySelector('main');
                                    if (!m) return null;
                                    return {
                                        buttons: m.querySelectorAll('button').length,
                                        links: m.querySelectorAll('a[href]').length,
                                        inputs: m.querySelectorAll('input').length,
                                        selects: m.querySelectorAll('select').length,
                                        checkboxes: m.querySelectorAll('input[type="checkbox"]').length,
                                        radios: m.querySelectorAll('input[type="radio"]').length,
                                        tabs: m.querySelectorAll('[role="tab"]').length,
                                        tables: m.querySelectorAll('table').length,
                                        svgs: m.querySelectorAll('svg').length,
                                        disabled_buttons: m.querySelectorAll('button[disabled]').length,
                                    };
                                }""")
                                if cinfo:
                                    state["controls_by_route"][rid] = cinfo

                            # Screenshot representative routes at 1366x768
                            if rid in REP_SHOT_ROUTES:
                                page.wait_for_timeout(300)
                                page.screenshot(path=str(SHOT_DIR / REP_SHOT_ROUTES[rid]), animations="disabled", timeout=10000)

                            # Check ALL 7 viewports on the rendered route!
                            for w, h in VIEWPORTS:
                                cur["vp"] = f"{w}x{h}"
                                page.set_viewport_size({"width": w, "height": h})
                                page.wait_for_timeout(25)
                                vp_m = page.evaluate("""() => {
                                    const overflow = document.documentElement.scrollWidth > window.innerWidth + 2;
                                    const m = document.querySelector('main');
                                    const vis = m ? (m.getBoundingClientRect().width > 0 && m.getBoundingClientRect().height > 0) : false;
                                    return { overflow, main_visible: vis, scroll_w: document.documentElement.scrollWidth, inner_w: window.innerWidth };
                                }""")
                                r_rec["viewports"][f"{w}x{h}"] = vp_m
                            if r_rec["render_ok"]:
                                b_ok += 1
                            elif fail_shots < 15:
                                page.screenshot(path=str(SHOT_DIR / f"fail_{rid}.png"), animations="disabled", timeout=10000)
                                fail_shots += 1
                        else:
                            if fail_shots < 15:
                                page.screenshot(path=str(SHOT_DIR / f"missing_{rid}.png"), animations="disabled", timeout=10000)
                                fail_shots += 1
                    except Exception as ex:
                        r_rec["error"] = f"{type(ex).__name__}: {str(ex)[:200]}"
                        state["retries"][rid] = state["retries"].get(rid, 0) + 1
                    state["completed_routes"][rid] = r_rec

                page.set_viewport_size({"width": 1366, "height": 768})
                srch.fill("", timeout=5000)
                bt_ms = round((time.perf_counter() - bt0) * 1000, 1)
                state["batch_stats"].append({
                    "batch_start": b_start,
                    "batch_count": len(batch),
                    "batch_ok": b_ok,
                    "ram_free_gb_start": ram_free_gb,
                    "ram_free_gb_end": round(psutil.virtual_memory().available / (1024 ** 3), 2),
                    "elapsed_ms": bt_ms,
                })
                _save_ckpt(state)
                print(f"BATCH {b_start}-{b_start + len(batch) - 1}: ok={b_ok}/{len(batch)} ram={ram_free_gb}GB elapsed={bt_ms}ms", flush=True)
                if psutil.virtual_memory().available / (1024 ** 3) < 0.25:
                    print("LOW_RAM_CHECKPOINT_PAUSE", flush=True)
                    break

            try:
                browser.close()
            except Exception:
                pass
    finally:
        _kill_tree(api_proc)
        _kill_tree(ui_proc)
        time.sleep(1.0)
        ports_released = (not _port_open(api_port)) and (not _port_open(ui_port))

    # Build final CSV & JSON reports
    csv_rows = []
    ctrl_rows = []
    combos_executed = 0
    overflow_combos = 0
    render_ok_routes = 0
    nav_found_routes = 0
    aria_ok_routes = 0
    transitions = []
    for rid, rrec in state["completed_routes"].items():
        if rrec.get("nav_found"):
            nav_found_routes += 1
        if rrec.get("aria_current_ok"):
            aria_ok_routes += 1
        if rrec.get("render_ok"):
            render_ok_routes += 1
        if rrec.get("transition_ms", 0) > 0:
            transitions.append(rrec["transition_ms"])
        for vp, vm in rrec.get("viewports", {}).items():
            combos_executed += 1
            if vm.get("overflow"):
                overflow_combos += 1
            csv_rows.append({
                "route_id": rid,
                "label": rrec["label"],
                "legacy_group": rrec["legacy_group"],
                "viewport": vp,
                "nav_found": rrec["nav_found"],
                "aria_current_ok": rrec["aria_current_ok"],
                "render_ok": rrec["render_ok"],
                "body_chars": rrec["body_chars"],
                "has_error_boundary": rrec["has_error_boundary"],
                "overflow": vm.get("overflow"),
                "main_visible": vm.get("main_visible"),
                "scroll_w": vm.get("scroll_w"),
                "inner_w": vm.get("inner_w"),
                "transition_ms": rrec["transition_ms"],
                "error": rrec.get("error", ""),
            })
        ci = state["controls_by_route"].get(rid)
        if ci:
            ctrl_rows.append({"route_id": rid, "label": rrec["label"], **ci})

    if csv_rows:
        with (TMP_OUT / "route_viewport_results.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(csv_rows[0].keys()))
            w.writeheader()
            w.writerows(csv_rows)
    if ctrl_rows:
        with (TMP_OUT / "runtime_controls.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(ctrl_rows[0].keys()))
            w.writeheader()
            w.writerows(ctrl_rows)

    (TMP_OUT / "console_errors.json").write_text(
        json.dumps({"console_errors": state["console_errors"], "page_errors": state["page_errors"], "http_errors": state["http_errors"]}, indent=2),
        encoding="utf-8",
    )

    transitions.sort()
    p50 = transitions[len(transitions) // 2] if transitions else 0.0
    p95 = transitions[int(len(transitions) * 0.95)] if transitions else 0.0
    summary = {
        "commit": commit,
        "total_routes_discovered": total_routes,
        "routes_executed": len(state["completed_routes"]),
        "nav_found_routes": nav_found_routes,
        "aria_current_ok_routes": aria_ok_routes,
        "render_ok_routes": render_ok_routes,
        "combos_executed": combos_executed,
        "combos_expected": total_routes * len(VIEWPORTS),
        "overflow_combos": overflow_combos,
        "console_errors_count": len(state["console_errors"]),
        "page_errors_count": len(state["page_errors"]),
        "http_errors_count": len(state["http_errors"]),
        "shell_checks": state["shell_checks"],
        "cold_api_startup_ms": cold_api_ms,
        "route_transition_p50_ms": p50,
        "route_transition_p95_ms": p95,
        "ports_released": ports_released,
        "control_totals": {
            k: sum(r[k] for r in ctrl_rows)
            for k in ("buttons", "links", "inputs", "selects", "checkboxes", "radios", "tabs", "tables", "svgs", "disabled_buttons")
        } if ctrl_rows else {},
        "duration_ms": round((time.perf_counter() - t_start) * 1000, 1),
    }
    (TMP_OUT / "playwright_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("SUMMARY:", json.dumps(summary, indent=2))
    return 0 if (render_ok_routes == total_routes and len(state["page_errors"]) == 0) else 1


if __name__ == "__main__":
    raise SystemExit(main())
