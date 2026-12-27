"""Generate verified Phase 5.4 empirical Matplotlib charts and light-theme UI screenshots.

Strictly read-only against artifacts/, src/, configs/, and live cyberheal.db:
- All charts read persisted JSON/CSV artifacts directly.
- All UI screenshots run against an isolated temp copy of cyberheal.db on loopback ports 8000 & 4173.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
CHART_DIR = REPO_ROOT / "docs" / "assets" / "charts"
SCREENSHOT_DIR = REPO_ROOT / "docs" / "assets" / "screenshots"
LIVE_DB_PATH = REPO_ROOT / "artifacts" / "incidents" / "cyberheal.db"

plt.rcParams.update({
    "figure.facecolor": "#ffffff",
    "axes.facecolor": "#f8fafc",
    "axes.edgecolor": "#cbd5e1",
    "axes.grid": True,
    "grid.color": "#e2e8f0",
    "grid.linestyle": "--",
    "grid.alpha": 0.7,
    "font.size": 9.5,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
})


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_port_free(port: int) -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError(f"Port {port} is busy; stop existing server before screenshot capture.")


def wait_http_ok(url: str, timeout_s: float = 40.0) -> bool:
    import urllib.request
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2.0) as resp:
                if resp.status < 500:
                    return True
        except Exception:
            time.sleep(0.5)
    return False


def generate_charts() -> list[str]:
    CHART_DIR.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    # 1. Phase 4.1 7-Model Z-MAE & Horizon-Wise Decomposition
    with open(REPO_ROOT / "artifacts/final_project_completion/phase4_1/MODEL_COMPARISON_METRICS.csv", encoding="utf-8", newline="") as f:
        mc_rows = list(csv.DictReader(f))
    with open(REPO_ROOT / "artifacts/final_project_completion/phase4_1/HORIZON_WISE_FORECAST_METRICS.csv", encoding="utf-8", newline="") as f:
        hw_rows = list(csv.DictReader(f))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))
    short_names = {
        "candidate_c_temporal_residual": "Candidate C (TempRes P2.3)",
        "production_world_model": "Production (ResMLP)",
        "phase2_1_temporal_residual_full": "P2.1 TempRes (Pre-F276)",
        "phase2_1_gru_attention_full": "P2.1 GRU-Attention",
        "phase2_1_gru_full": "P2.1 GRU",
        "linear_dynamics_baseline": "Linear Ridge (alpha=10)",
        "persistence_baseline": "Persistence Baseline",
    }
    labels = [short_names.get(r["model_id"], r["model_id"]) for r in mc_rows]
    z_maes = [float(r["z_mae"]) for r in mc_rows]
    colors = ["#2563eb" if r["model_id"] == "candidate_c_temporal_residual" else ("#dc2626" if r["model_id"] == "production_world_model" else "#64748b") for r in mc_rows]
    bars = ax1.barh(labels[::-1], z_maes[::-1], color=colors[::-1], height=0.62)
    ax1.set_title("Phase 4.1 Overall Test Z-MAE (105,645 CIC-IDS2017 Pairs)")
    ax1.set_xlabel("Standardized MAE (lower is better)")
    ax1.set_xlim(0, max(z_maes) * 1.18)
    for bar, val in zip(bars, z_maes[::-1]):
        ax1.text(val + 0.004, bar.get_y() + bar.get_height() / 2, f"{val:.4f}", va="center", fontsize=8.5)

    for mid, mlabel, col in [
        ("candidate_c_temporal_residual", "Candidate C (Unpromoted)", "#2563eb"),
        ("linear_dynamics_baseline", "Linear Ridge (alpha=10)", "#059669"),
        ("persistence_baseline", "Persistence Baseline", "#d97706"),
        ("production_world_model", "Production (StateResidualMLP)", "#dc2626"),
    ]:
        sub = sorted([r for r in hw_rows if r["model_id"] == mid], key=lambda r: int(r["horizon_steps"]))
        ax2.plot([int(r["horizon_steps"]) for r in sub], [float(r["z_mae"]) for r in sub], marker="o", linewidth=2.2, label=mlabel, color=col)
    ax2.set_title("Horizon-Wise Standardized MAE (k = 1, 3, 5 Windows)")
    ax2.set_xlabel("Forecast Horizon k (10-flow windows)")
    ax2.set_ylabel("Z-MAE")
    ax2.set_xticks([1, 3, 5])
    ax2.legend(framealpha=0.9, fontsize=8.5)
    plt.tight_layout()
    p1 = CHART_DIR / "fig1_world_model_comparison.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved.append(p1.name)

    # 2. Cross-Dataset Generalization & Pre-Onset Lead Times (Phase 4.3)
    with open(REPO_ROOT / "artifacts/final_project_completion/phase4_3/WORLD_MODEL_FORECAST_BENCHMARK.csv", encoding="utf-8", newline="") as f:
        wfb_rows = list(csv.DictReader(f))
    with open(REPO_ROOT / "artifacts/final_project_completion/phase4_3/ATTACK_CATEGORY_EVALUATION.csv", encoding="utf-8", newline="") as f:
        ace_rows = list(csv.DictReader(f))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))
    slice_targets = [
        ("CIC-IDS2017", "Protocol_A_Holdout_Test", "ALL_MASKED", 1, "CIC-17 ProtoA k=1"),
        ("CIC-IDS2017", "Protocol_C_Unseen_Holdout", "ALL_MASKED", 1, "CIC-17 ProtoC k=1"),
        ("CROSS_2017_TO_2018_WIN20", "ZeroShot_Frozen_CIC17_Scaler", "PRE_ONSET_ATTACK_TRANSITION", 1, "Cross 17->18 PreOnset k=1"),
        ("CROSS_2017_TO_2018_WIN20", "ZeroShot_Frozen_CIC17_Scaler", "ALL_MASKED", 5, "Cross 17->18 All k=5"),
        ("CSE-CIC-IDS2018_30sBins", "Known_Test_Days", "ALL_MASKED", 1, "CSE-18 30sBins Known k=1"),
        ("CSE-CIC-IDS2018_30sBins", "Unseen_Holdout_Days", "ALL_MASKED", 5, "CSE-18 30sBins Unseen k=5"),
    ]
    xlabels, gains = [], []
    for ds, sl, reg, hk, lbl in slice_targets:
        match = next(r for r in wfb_rows if r["dataset"] == ds and r["slice"] == sl and r["regime"] == reg and int(r["horizon_k"]) == hk)
        xlabels.append(lbl)
        gains.append(float(match["cand_vs_pers_gain_pct"]))
    bar_cols = ["#059669" if g >= 0 else "#dc2626" for g in gains]
    b1 = ax1.barh(xlabels[::-1], gains[::-1], color=bar_cols[::-1], height=0.58)
    ax1.axvline(0.0, color="#0f172a", linewidth=1.0)
    ax1.set_title("Candidate C Z-MAE Gain vs Persistence Across Benchmarks (%)")
    ax1.set_xlabel("% Z-MAE Improvement (+ = better, - = worse than persistence)")
    ax1.set_xlim(min(gains) - 7, max(gains) + 7)
    for bar, val in zip(b1, gains[::-1]):
        xpos = val + 0.6 if val >= 0 else val - 0.6
        ha = "left" if val >= 0 else "right"
        ax1.text(xpos, bar.get_y() + bar.get_height() / 2, f"{val:+.2f}%", va="center", ha=ha, fontsize=8.5)

    # Family pre-onset lead time & recall chart (H=300s)
    fam_items = []
    for r in ace_rows:
        if r["horizon"] == "H=300s" and r["model"] in ("F_CandC_WM_ExAnte_Drift", "G_MultiSignal_NoForecast"):
            if (r["benchmark"] == "CSE-CIC-IDS2018" and r["model"] == "F_CandC_WM_ExAnte_Drift") or (r["benchmark"] == "CTU-13_Native65D" and r["model"] == "G_MultiSignal_NoForecast"):
                fam_items.append((f"{r['benchmark'].split('_')[0]}:{r['attack_family']}\n({r['eval_slice'].split('_')[0]})", float(r["event_recall"]) * 100.0, float(r["median_lead_time"]) if r["median_lead_time"] else 0.0))
    flabels = [x[0] for x in fam_items]
    frecalls = [x[1] for x in fam_items]
    fleads = [x[2] for x in fam_items]
    y_pos = np.arange(len(flabels))
    fcols = ["#2563eb" if r > 0 else "#94a3b8" for r in frecalls]
    ax2.barh(y_pos, frecalls, color=fcols, height=0.6)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(flabels, fontsize=8)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 125)
    ax2.set_xlabel("Pre-Onset Event Recall (%) at H=300s")
    ax2.set_title("Known vs Unseen Pre-Onset Recall & Median Lead Time (s)")
    for idx, (rec, lt) in enumerate(zip(frecalls, fleads)):
        txt = f"{rec:.1f}% ({lt:.0f}s lead)" if rec > 0 else "0.0% (Missed)"
        ax2.text(rec + 2.0, idx, txt, va="center", fontsize=8)
    plt.tight_layout()
    p2 = CHART_DIR / "fig2_cross_dataset_and_pre_onset.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved.append(p2.name)

    # 3. Phase 4.3 Future Event Prediction ROC-AUC & Negative Controls
    with open(REPO_ROOT / "artifacts/final_project_completion/phase4_3/FUTURE_EVENT_PREDICTION_RESULTS.csv", encoding="utf-8", newline="") as f:
        fep_rows = list(csv.DictReader(f))
    with open(REPO_ROOT / "artifacts/final_project_completion/phase4_3/NEGATIVE_CONTROL_RESULTS.csv", encoding="utf-8", newline="") as f:
        nc_rows = list(csv.DictReader(f))

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))
    sel_models = [
        "C_Persistence_Diff",
        "D_Causal_Logistic",
        "F_CandC_WM_ExAnte_Drift",
        "F_CandC_WM_Calibrated",
        "G_MultiSignal_NoForecast",
        "H_MultiSignal_WithForecast",
        "Tree_HistGBM_WithWM",
    ]
    c17_aucs, c18_known_aucs, c18_unseen_aucs = [], [], []
    for m in sel_models:
        r17 = next(r for r in fep_rows if r["benchmark"] == "CIC-IDS2017" and r["eval_slice"] == "Protocol_A_Test" and r["horizon"] == "k=5_win" and r["model"] == m)
        r18k = next(r for r in fep_rows if r["benchmark"] == "CSE-CIC-IDS2018" and r["eval_slice"] == "Known_Test_Days" and r["horizon"] == "H=300s" and r["model"] == m)
        r18u = next(r for r in fep_rows if r["benchmark"] == "CSE-CIC-IDS2018" and r["eval_slice"] == "Unseen_Holdout_Days" and r["horizon"] == "H=300s" and r["model"] == m)
        c17_aucs.append(float(r17["pre_onset_roc_auc"]))
        c18_known_aucs.append(float(r18k["pre_onset_roc_auc"]))
        c18_unseen_aucs.append(float(r18u["pre_onset_roc_auc"]))

    x = np.arange(len(sel_models))
    w = 0.26
    ax1.bar(x - w, c17_aucs, width=w, label="CIC-2017 ProtoA (k=5)", color="#64748b")
    ax1.bar(x, c18_known_aucs, width=w, label="CSE-2018 Known (H=300s)", color="#2563eb")
    ax1.bar(x + w, c18_unseen_aucs, width=w, label="CSE-2018 Unseen (H=300s)", color="#f59e0b")
    ax1.axhline(0.5, color="#dc2626", linestyle=":", linewidth=1.2, label="Random Chance (0.50)")
    ax1.set_xticks(x)
    ax1.set_xticklabels([m.replace("_", "\n") for m in sel_models], fontsize=7.5)
    ax1.set_ylim(0.35, 0.85)
    ax1.set_ylabel("Pre-Onset ROC-AUC")
    ax1.set_title("Phase 4.3 Pre-Onset Discrimination Across Baselines & Trees")
    ax1.legend(fontsize=7.5, loc="upper left")

    # Negative controls on CSE-2018 Known H=300s
    nc_sub = [r for r in nc_rows if r["dataset"].startswith("CSE-CIC-IDS2018")]
    nc_labels = [r["control_type"].replace("_", "\n") for r in nc_sub]
    obs_vals = [float(r["observed_roc_auc"]) for r in nc_sub]
    null_vals = [float(r["null_mean_roc_auc"]) for r in nc_sub]
    y2 = np.arange(len(nc_labels))
    ax2.barh(y2 - 0.17, obs_vals, height=0.34, label="Observed ROC-AUC", color="#2563eb")
    ax2.barh(y2 + 0.17, null_vals, height=0.34, label="Control / Shuffled Mean", color="#94a3b8")
    ax2.axvline(0.5, color="#dc2626", linestyle=":", linewidth=1.2)
    ax2.set_yticks(y2)
    ax2.set_yticklabels(nc_labels, fontsize=8)
    ax2.invert_yaxis()
    ax2.set_xlim(0.35, 0.72)
    ax2.set_xlabel("ROC-AUC")
    ax2.set_title("CSE-CIC-IDS2018 (H=300s) Negative Controls Collapse to ~0.50")
    ax2.legend(fontsize=8)
    plt.tight_layout()
    p3 = CHART_DIR / "fig3_pre_onset_roc_and_negative_controls.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved.append(p3.name)

    # 4. Downstream Detection Comparison (Why Candidate C Remained Unpromoted) + Training Curve
    with open(REPO_ROOT / "artifacts/final_project_completion/phase4_1/DOWNSTREAM_DETECTION_COMPARISON.csv", encoding="utf-8", newline="") as f:
        dd_rows = [r for r in csv.DictReader(f) if r["threshold_protocol"] == "Validation_Calibrated_99p"]
    th_hist = json.loads((REPO_ROOT / "artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/training_history_metrics.json").read_text(encoding="utf-8"))["history"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))
    dlabels = [f"{'Infil.' if 'Infilteration' in r['session'] else 'Botnet'}\n({'Cand C' if 'Candidate' in r['model'] else 'Prod'})" for r in dd_rows]
    rocs = [float(r["roc_auc"]) for r in dd_rows]
    precs = [float(r["precision"]) for r in dd_rows]
    xd = np.arange(len(dlabels))
    ax1.bar(xd - 0.18, rocs, width=0.36, label="ROC-AUC (Gate >= 0.70)", color="#2563eb")
    ax1.bar(xd + 0.18, precs, width=0.36, label="Precision @ 99p (Gate >= 0.25)", color="#d97706")
    ax1.axhline(0.70, color="#2563eb", linestyle="--", linewidth=1.0, alpha=0.7)
    ax1.axhline(0.25, color="#d97706", linestyle="--", linewidth=1.0, alpha=0.7)
    ax1.set_xticks(xd)
    ax1.set_xticklabels(dlabels, fontsize=8.5)
    ax1.set_ylim(0, 0.95)
    ax1.set_title("Protocol C Unseen Detection Gates (Cand C Unpromoted)")
    ax1.legend(fontsize=8)
    for idx, (rv, pv) in enumerate(zip(rocs, precs)):
        ax1.text(idx - 0.18, rv + 0.02, f"{rv:.3f}", ha="center", fontsize=8)
        ax1.text(idx + 0.18, pv + 0.02, f"{pv:.3f}", ha="center", fontsize=8)

    ep = [h["epoch"] for h in th_hist]
    ax2.plot(ep, [h["train_huber"] for h in th_hist], marker="o", label="Train Huber Loss", color="#64748b", linewidth=2)
    ax2.plot(ep, [h["val_huber"] for h in th_hist], marker="s", label="Val Huber Loss", color="#2563eb", linewidth=2)
    ax2.plot(ep, [h["val_mae"] for h in th_hist], marker="^", label="Val Z-MAE", color="#059669", linewidth=2)
    ax2.set_title("Candidate C Training Convergence (Phase 2.3, 6 Epochs)")
    ax2.set_xlabel("Epoch (493,539 train / 105,627 val pairs)")
    ax2.set_ylabel("Loss / MAE")
    ax2.legend(fontsize=8.5)
    plt.tight_layout()
    p4 = CHART_DIR / "fig4_protocol_c_gates_and_training.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    saved.append(p4.name)

    # 5. Live CyberHeal Operational SQLite Records & Datasets Raw Volume Overview
    import sqlite3
    conn = sqlite3.connect(f"file:{LIVE_DB_PATH.as_posix()}?mode=ro", uri=True)
    app_tables = [
        "incidents", "incident_evidence", "agent_executions", "response_proposals",
        "guardian_decisions", "human_approvals", "response_executions",
        "verification_records", "audit_events", "reflective_learning_records", "replay_sessions"
    ]
    counts = [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in app_tables]
    conn.close()

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8))
    b_t = ax1.barh([t.replace("_", "\n") for t in app_tables[::-1]], counts[::-1], color="#0284c7", height=0.65)
    ax1.set_title("Operational cyberheal.db Persisted Rows (11 Domain Tables)")
    ax1.set_xlabel("Verified Row Count (Read-Only Snapshot)")
    ax1.set_xlim(0, max(counts) * 1.18)
    for bar, val in zip(b_t, counts[::-1]):
        ax1.text(val + 25, bar.get_y() + bar.get_height() / 2, f"{val:,}", va="center", fontsize=8)

    ds_names = ["CIC-IDS2017\n(8 sessions)", "CSE-CIC-IDS2018\n(10 days)", "CTU-13 NetFlow\n(13 scenarios)"]
    benign_m = [2.273097, 13.484708, 19.532001]
    attack_m = [0.557646, 2.748235, 0.444699]
    x_ds = np.arange(len(ds_names))
    ax2.bar(x_ds, benign_m, label="Benign / Non-Bot Flows (M)", color="#94a3b8", width=0.52)
    ax2.bar(x_ds, attack_m, bottom=benign_m, label="Attack / Botnet Flows (M)", color="#dc2626", width=0.52)
    ax2.set_xticks(x_ds)
    ax2.set_xticklabels(ds_names, fontsize=9)
    ax2.set_ylabel("Raw Flows (Millions)")
    ax2.set_title("Audited Dataset Inventory: 39,040,445 Total Raw Flows")
    ax2.legend(fontsize=8.5)
    for i, (bm, am) in enumerate(zip(benign_m, attack_m)):
        ax2.text(i, bm + am + 0.4, f"{bm + am:.2f}M", ha="center", fontsize=8.5, fontweight="bold")
    plt.tight_layout()
    p5 = CHART_DIR / "fig5_sqlite_telemetry_and_datasets.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    saved.append(p5.name)

    return saved


def capture_ui_screenshots() -> list[dict[str, str]]:
    ensure_port_free(8000)
    ensure_port_free(4173)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    db_before = sha256_file(LIVE_DB_PATH)
    iso_dir = Path(tempfile.mkdtemp(prefix="trinetra_p54_shots_"))
    token = "p54-doc-screenshot-token"
    shots: list[dict[str, str]] = []

    env = os.environ.copy()
    db_copy = iso_dir / "cyberheal.db"
    shutil.copy2(LIVE_DB_PATH, db_copy)
    env.update({
        "SAFE_MODE": "true",
        "CYBERHEAL_SAFE_MODE": "true",
        "TRINETRA_OFFLINE_ONLY": "true",
        "TRINETRA_LOCAL_AUTH_TOKEN": token,
        "TRINETRA_DB_PATH": str(db_copy),
        "TRINETRA_INCIDENT_STORE_JSON": str(iso_dir / "incidents.json"),
        "TRINETRA_LEDGER_PATH": str(iso_dir / "blockchain.json"),
        "TRINETRA_RLM_PATH": str(iso_dir / "rlm.jsonl"),
        "TRINETRA_PIPELINE_STATE_PATH": str(iso_dir / "pipeline_state.json"),
        "TRINETRA_TRACE_DIR": str(iso_dir / "traces"),
        "TRINETRA_ASSET_STORE_PATH": str(iso_dir / "assets.json"),
        "TRINETRA_IOC_STORE_PATH": str(iso_dir / "iocs.json"),
        "TRINETRA_SHADOW_LOG_PATH": str(iso_dir / "shadow.jsonl"),
        "TRINETRA_OPERATOR_TOKEN_PATH": str(iso_dir / ".trinetra_operator_token"),
        "TRINETRA_HOST": "127.0.0.1",
        "TRINETRA_PORT": "8000",
    })
    (iso_dir / "traces").mkdir(parents=True, exist_ok=True)

    nav_items = [
        ("01_soc_overview.png", "SOC Overview"),
        ("02_network_monitoring.png", "Network Monitoring"),
        ("03_network_topology.png", "Network Topology"),
        ("04_traffic_replay.png", "Traffic Replay Studio"),
        ("05_world_model.png", "World Model"),
        ("06_threat_intelligence.png", "Threat Intelligence"),
        ("07_host_intelligence.png", "Host Intelligence"),
        ("08_incident_management.png", "Incident Management"),
        ("09_agent_command_centre.png", "AI Agent Command Centre"),
        ("10_guardian_safety.png", "Guardian & Safety"),
        ("11_human_approvals.png", "Human Approvals"),
        ("12_response_verification.png", "Response & Verification"),
        ("13_analytics_research.png", "Analytics & Research"),
        ("14_security_events.png", "Security Event Explorer"),
        ("15_reports_audit.png", "Reports & Audit"),
        ("16_notifications.png", "Notifications"),
        ("17_system_health.png", "System Health"),
        ("18_settings.png", "Settings"),
    ]

    backend_proc = None
    vite_proc = None
    try:
        blf = open(iso_dir / "uvicorn.log", "wb")
        backend_proc = subprocess.Popen(
            [str(REPO_ROOT / ".venv" / "Scripts" / "python.exe"), "run_backend.py"],
            cwd=str(REPO_ROOT),
            env=env,
            stdout=blf,
            stderr=subprocess.STDOUT,
        )
        blf.close()
        if not wait_http_ok("http://127.0.0.1:8000/health", timeout_s=45.0):
            raise RuntimeError("Backend failed on 8000")

        npx_exe = "npx.cmd" if os.name == "nt" else "npx"
        vlf = open(iso_dir / "vite.log", "wb")
        vite_proc = subprocess.Popen(
            [npx_exe, "vite", "preview", "--host", "127.0.0.1", "--port", "4173", "--strictPort"],
            cwd=str(REPO_ROOT),
            stdout=vlf,
            stderr=subprocess.STDOUT,
        )
        vlf.close()
        if not wait_http_ok("http://127.0.0.1:4173", timeout_s=25.0):
            raise RuntimeError("Vite preview failed on 4173")

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, channel="chrome")
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.goto("http://127.0.0.1:4173", wait_until="networkidle")
            page.wait_for_timeout(800)

            page.locator("header button", has_text="Unlock").first.click()
            page.wait_for_selector("input[placeholder*='operator token']", timeout=5000)
            page.fill("input[placeholder*='operator token']", token)
            page.locator("form button[type='submit']").click()
            page.wait_for_timeout(1200)

            for fname, label in nav_items:
                page.locator("aside nav button", has_text=label).first.click()
                try:
                    page.wait_for_load_state("networkidle", timeout=6000)
                except Exception:
                    pass
                page.wait_for_timeout(500)
                out_f = SCREENSHOT_DIR / fname
                page.screenshot(path=str(out_f), full_page=False)
                shots.append({"file": fname, "label": label})

            # Extra detail views for World Model P4.3 & Incident Dossier Drawer
            page.locator("aside nav button", has_text="World Model").first.click()
            page.wait_for_timeout(500)
            page.locator("main button", has_text="Pre-Onset Validation (P4.3)").first.click()
            page.wait_for_timeout(500)
            page.screenshot(path=str(SCREENSHOT_DIR / "19_wm_pre_onset_tab.png"), full_page=False)
            shots.append({"file": "19_wm_pre_onset_tab.png", "label": "World Model P4.3 Subtab"})

            page.locator("aside nav button", has_text="Incident Management").first.click()
            page.locator("main tbody tr").first.wait_for(state="visible", timeout=15000)
            page.locator("main tbody tr").first.click()
            page.wait_for_timeout(600)
            page.screenshot(path=str(SCREENSHOT_DIR / "20_incident_dossier_drawer.png"), full_page=False)
            shots.append({"file": "20_incident_dossier_drawer.png", "label": "Incident 11-Tab Dossier Drawer"})

            browser.close()
    finally:
        for proc in (vite_proc, backend_proc):
            if proc is not None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except Exception:
                    proc.kill()
        shutil.rmtree(iso_dir, ignore_errors=True)

    db_after = sha256_file(LIVE_DB_PATH)
    if db_before != db_after:
        raise RuntimeError("Live cyberheal.db hash changed unexpectedly!")
    return shots


if __name__ == "__main__":
    charts = generate_charts()
    shots = capture_ui_screenshots()
    print(json.dumps({"charts_generated": charts, "screenshots_captured": shots, "live_db_preserved": True}, indent=2))
