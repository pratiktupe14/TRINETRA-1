"""TRINETRA Phase 6.6.1 Step 3 — Read-Only Task 4 Domain Shift, IPv4/IPv6 & Calibration Diagnostics + Charts."""

from __future__ import annotations

import json
import pickle
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "configs"))

from shield_rca.network_state.state_schema import STATE_FEATURE_NAMES
from shield_rca.world_model.candidate_d import MultiScaleGroupGatedTCN
from shield_rca.world_model.candidate_e import ForecastHazardFusionTCN
from shield_rca.world_model.candidate_f import build_fusion_matrix
from shield_rca.world_model.risk_intelligence import AdvancedRiskIntelligenceEngine, RiskIntelligenceInput
from shield_rca.world_model.alert_policy import AlertPolicyConfig
from shield_rca.world_model.service import PredictiveService

TMP_DIR = Path("D:/TRINETRA/tmp/phase6_6_1_30min")
CHARTS_DIR = REPO_ROOT / "artifacts" / "phase6_6_1_charts"
OUT_IPV4_V6 = REPO_ROOT / "TRINETRA_IPV4_IPV6_COMPARISON.json"
OUT_DIAG = TMP_DIR / "domain_shift_diagnostics.json"


def _dist_stats(arr: list[float]) -> dict[str, float]:
    if not arr:
        return {"count": 0, "mean": 0.0, "std": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0}
    a = np.asarray(arr, dtype=np.float64)
    return {
        "count": int(len(a)),
        "mean": round(float(np.mean(a)), 4),
        "std": round(float(np.std(a)), 4),
        "p50": round(float(np.percentile(a, 50)), 4),
        "p95": round(float(np.percentile(a, 95)), 4),
        "max": round(float(np.max(a)), 4),
    }


def _symlog(x: np.ndarray) -> np.ndarray:
    return np.sign(x) * np.log1p(np.abs(x))


def main() -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    metrics_30m = json.loads((REPO_ROOT / "TRINETRA_30_MINUTE_LIVE_METRICS.json").read_text(encoding="utf-8"))
    bench_30m = json.loads((REPO_ROOT / "TRINETRA_LONG_DURATION_RESOURCE_BENCHMARK.json").read_text(encoding="utf-8"))
    flows: list[dict[str, Any]] = json.loads((TMP_DIR / "captured_flows_all.json").read_text(encoding="utf-8"))
    shadow_rows: list[dict[str, Any]] = json.loads((TMP_DIR / "shadow_rows_all.json").read_text(encoding="utf-8"))
    states_npz = np.load(TMP_DIR / "captured_states_all.npz")
    states = states_npz["states"].astype(np.float32)  # (N_states, 280)
    state_ts = states_npz["timestamps"]

    # 1. IPv4 vs IPv6 Feature-Level Flow Comparison
    v4_flows = [f for f in flows if int(f.get("ip_version", 4)) == 4]
    v6_flows = [f for f in flows if int(f.get("ip_version", 4)) == 6]
    nat64_count = sum(1 for f in v6_flows if str(f.get("dst_ip", "")).startswith("64:ff9b:") or str(f.get("src_ip", "")).startswith("64:ff9b:"))

    def _summarize_group(sub: list[dict[str, Any]]) -> dict[str, Any]:
        protos = Counter(str(f.get("protocol_name", "OTHER")) for f in sub)
        dirs = Counter(str(f.get("flow_direction", "OTHER")) for f in sub)
        dports = Counter(int(f.get("dst_port", 0)) for f in sub)
        return {
            "flow_count": len(sub),
            "protocol_counts": dict(protos),
            "udp_share": round(protos.get("UDP", 0) / max(len(sub), 1), 4),
            "tcp_share": round(protos.get("TCP", 0) / max(len(sub), 1), 4),
            "direction_counts": dict(dirs),
            "top_dst_ports": [{"port": p, "count": c} for p, c in dports.most_common(10)],
            "packet_count": _dist_stats([float(f.get("packet_count", 0)) for f in sub]),
            "byte_count": _dist_stats([float(f.get("byte_count", 0)) for f in sub]),
            "duration_s": _dist_stats([float(f.get("duration_s", 0)) for f in sub]),
            "flow_bytes_per_s": _dist_stats([float(f.get("flow_bytes_per_s", 0)) for f in sub]),
            "flow_packets_per_s": _dist_stats([float(f.get("flow_packets_per_s", 0)) for f in sub]),
            "syn_flag_cnt": _dist_stats([float(f.get("syn_flag_cnt", 0)) for f in sub]),
            "ack_flag_cnt": _dist_stats([float(f.get("ack_flag_cnt", 0)) for f in sub]),
            "rst_flag_cnt": _dist_stats([float(f.get("rst_flag_cnt", 0)) for f in sub]),
            "zero_tcp_flags_fraction": round(
                sum(1 for f in sub if (f.get("syn_flag_cnt", 0) + f.get("ack_flag_cnt", 0) + f.get("rst_flag_cnt", 0)) == 0) / max(len(sub), 1),
                4,
            ),
        }

    ipv4_v6_comp = {
        "session_id": metrics_30m["session_id"],
        "service_final_totals": {
            "ipv4_flows": metrics_30m["traffic_and_flows"]["ipv4_flows_service_final"],
            "ipv6_flows": metrics_30m["traffic_and_flows"]["ipv6_flows_service_final"],
            "total_completed_flows": metrics_30m["traffic_and_flows"]["completed_flows"],
        },
        "harvested_flows_analyzed": len(flows),
        "ipv6_nat64_64ff9b_flows": nat64_count,
        "ipv6_nat64_share_of_ipv6": round(nat64_count / max(len(v6_flows), 1), 4),
        "ipv4": _summarize_group(v4_flows),
        "ipv6": _summarize_group(v6_flows),
    }
    OUT_IPV4_V6.write_text(json.dumps(ipv4_v6_comp, indent=2), encoding="utf-8")

    # 2. Load CIC-IDS2017 preprocessor_v2.json + Production state_scaler.joblib
    prep = json.loads((REPO_ROOT / "artifacts/world_model/candidates/candidate_d/D1_cicids2017/preprocessor_v2.json").read_text(encoding="utf-8"))
    mean_c17 = np.asarray(prep["mean"], dtype=np.float32)
    scale_c17 = np.asarray(prep["scale"], dtype=np.float32)
    const_mask_c17 = np.asarray(prep["constant_mask"], dtype=bool)
    clip_z = float(prep.get("clip_z", 12.0))

    prod_scaler = joblib.load(REPO_ROOT / "artifacts/world_model/state_scaler.joblib")

    # Inspect raw vs symlog-scaled live states vs CIC-17 training distribution
    raw_norms = np.linalg.norm(states, axis=1)
    raw_max_abs = np.max(np.abs(states), axis=1)
    symlog_states = _symlog(states)
    safe_scale = np.where(scale_c17 > 1e-6, scale_c17, 1.0)
    z_c17 = (symlog_states - mean_c17) / safe_scale
    z_c17 = np.where(const_mask_c17, 0.0, z_c17)
    z_c17_clipped = np.clip(z_c17, -clip_z, clip_z).astype(np.float32)

    # Which non-constant CIC-17 dims show highest |z| shift on live Wi-Fi?
    mean_abs_z_per_dim = np.mean(np.abs(z_c17), axis=0)
    top_shifted_idx = np.argsort(-mean_abs_z_per_dim)[:15]
    top_shifted_features = [
        {
            "dim_index": int(i),
            "feature_name": STATE_FEATURE_NAMES[int(i)],
            "live_raw_mean": round(float(np.mean(states[:, i])), 4),
            "cic17_symlog_mean": round(float(mean_c17[i]), 4),
            "cic17_symlog_scale": round(float(scale_c17[i]), 4),
            "live_mean_abs_z": round(float(mean_abs_z_per_dim[i]), 4),
            "cic17_constant": bool(const_mask_c17[i]),
        }
        for i in top_shifted_idx
    ]
    # Also check how many dims that were constant in CIC-17 are non-zero in live Wi-Fi!
    const_but_nonzero_live = [
        {"dim_index": int(i), "feature_name": STATE_FEATURE_NAMES[int(i)], "live_nonzero_frac": round(float(np.mean(np.abs(states[:, i]) > 1e-6)), 4)}
        for i in np.where(const_mask_c17)[0]
        if np.any(np.abs(states[:, i]) > 1e-6)
    ]

    # 3. Read-Only Side-by-Side E1 + D1 + F3_MoE Comparison: Unscaled (current live path) vs Symlog+Preprocessor_v2
    ck_e1 = torch.load(REPO_ROOT / "artifacts/world_model/candidates/candidate_e/E1_cic17_fusion/checkpoint_best.pt", map_location="cpu", weights_only=False)
    mod_e1 = ForecastHazardFusionTCN(state_dim=280, horizons=(1, 3, 5))
    mod_e1.load_state_dict(ck_e1["model_state"] if "model_state" in ck_e1 else ck_e1)
    mod_e1.eval()

    ck_d1 = torch.load(REPO_ROOT / "artifacts/world_model/candidates/candidate_d/D1_cicids2017/checkpoint_best.pt", map_location="cpu", weights_only=False)
    mod_d1 = MultiScaleGroupGatedTCN(state_dim=280, horizons=(1, 3, 5))
    mod_d1.load_state_dict(ck_d1["model_state"] if "model_state" in ck_d1 else ck_d1)
    mod_d1.eval()

    with (REPO_ROOT / "artifacts/world_model/candidates/candidate_f/candidate_f_bundle.pkl").open("rb") as fh:
        f3_bundle = pickle.load(fh)
    f3 = f3_bundle["f3_moe"]

    def _run_e1_path(arr_2d: np.ndarray, label: str) -> dict[str, Any]:
        e1_probs, e1_logits, sigmas, f_scores, f3_probs, abs_flags = [], [], [], [], [], []
        ri_eng = AdvancedRiskIntelligenceEngine(policy_config=AlertPolicyConfig(high_threshold=0.60, persistence_steps=2))
        n = len(arr_2d)
        m_t = torch.ones((1, 8, 280), dtype=torch.float32)
        p_t = torch.tensor([[0.333, 0.0, 1.0, 0.65]], dtype=torch.float32)
        dt_t = torch.tensor([0.0], dtype=torch.float32)
        prev_mu = None
        for idx in range(n):
            lo = max(0, idx - 7)
            win = arr_2d[lo : idx + 1]
            if len(win) < 8:
                win = np.vstack([np.repeat(win[:1], 8 - len(win), axis=0), win])
            xb = torch.from_numpy(win[None, :, :].astype(np.float32))
            with torch.no_grad():
                out_m = mod_e1.forward_multitask(xb, m_t, p_t, dt_t)
                out_d = mod_d1.forward_multitask(xb, m_t, p_t, dt_t)
            mu1 = out_m["mu_future"][0, 0].numpy()
            sig1 = float(torch.mean(torch.exp(out_m["log_sigma"][0, 0])).item())
            d_mu1 = out_d["mu_future"][0, 0].numpy()
            logit = float(out_m["curr_attack_logit"].squeeze().item())
            cp = float(torch.sigmoid(out_m["curr_attack_logit"].squeeze()).item())
            hm = torch.sigmoid(out_m["hazard_logits_multi"][0]).numpy()
            fs_val = float(np.mean(np.abs(d_mu1 - win[-1])))
            chr_val = float(np.mean(np.abs(win[-1] - prev_mu))) if prev_mu is not None else 0.0
            prev_mu = mu1.copy()

            X_f, exp_f, _ = build_fusion_matrix(
                forecast_score=np.array([fs_val]),
                causal_hist_residual=np.array([chr_val]),
                current_attack_prob=np.array([cp]),
                hazard_multi=hm[None, :],
                stat_clf_prob=np.array([cp]),
                forecast_uncertainty=np.array([sig1]),
                missing_feature_fraction=np.array([0.0]),
                domain_compatibility=np.array([1.0]),
                domains=["cic17"],
                hazard_head_valid=np.array([0.0]),
            )
            f3_out = f3.predict(X=X_f, experts=exp_f, domains=["cic17"])
            cal_p = {"current_threat_prob": float(f3_out["current_threat_prob"][0]), "future_attack_prob": float(f3_out["current_threat_prob"][0])}
            ri = ri_eng.assess(
                RiskIntelligenceInput(
                    forecast_score=fs_val,
                    causal_historical_residual=chr_val,
                    current_attack_prob=cp,
                    multi_horizon_hazard_probs={},
                    statistical_classifier_prob=cp,
                    forecast_uncertainty=sig1,
                    missing_feature_fraction=0.0,
                    domain_compatibility=1.0,
                    domain_name="cic17",
                    hazard_head_valid=False,
                ),
                step_idx=idx,
                session_id=f"diag_{label}",
                calibrated_model_probs=cal_p,
            )
            e1_logits.append(logit)
            e1_probs.append(cp)
            sigmas.append(sig1)
            f_scores.append(fs_val)
            f3_probs.append(float(ri.current_threat_prob))
            abs_flags.append(bool(ri.abstention_status))

        return {
            "label": label,
            "states_evaluated": n,
            "e1_raw_logit": _dist_stats(e1_logits),
            "e1_sigmoid_prob": _dist_stats(e1_probs),
            "e1_sigma_uncertainty": _dist_stats(sigmas),
            "d1_forecast_excursion_mae": _dist_stats(f_scores),
            "final_fused_f3_prob": _dist_stats(f3_probs),
            "high_warning_gt_0_60_fraction": round(float(np.mean(np.asarray(f3_probs) >= 0.60)), 4),
            "abstention_count": sum(1 for a in abs_flags if a),
            "abstention_fraction": round(sum(1 for a in abs_flags if a) / max(n, 1), 4),
            "per_step_f3_probs": [round(float(x), 4) for x in f3_probs],
            "per_step_e1_probs": [round(float(x), 4) for x in e1_probs],
        }

    diag_unscaled = _run_e1_path(states, "live_unscaled_actual")
    diag_scaled = _run_e1_path(z_c17_clipped, "live_symlog_preprocessor_v2")

    # Correlate shadow scores with live IPv6 ratio near each state's timestamp
    prod_svc = PredictiveService()
    prod_risks_harvested: list[float] = []
    for s in states:
        pr_res = prod_svc.execute_from_state(current_state=s, horizons=[1])
        prod_risks_harvested.append(float(pr_res["forecast_horizons"][0]["risk_estimate"]["risk_score"]))

    diag = {
        "session_id": metrics_30m["session_id"],
        "states_analyzed": int(len(states)),
        "production_best_model_risk": _dist_stats(prod_risks_harvested),
        "production_scaler_type": type(prod_scaler).__name__,
        "live_raw_state_l2_norm": _dist_stats(raw_norms.tolist()),
        "live_raw_state_max_abs": _dist_stats(raw_max_abs.tolist()),
        "cic17_symlog_ood_gt3_fraction_per_state": round(float(np.mean(np.abs(z_c17[:, ~const_mask_c17]) > 3.0)), 4),
        "cic17_symlog_ood_gt12_fraction_per_state": round(float(np.mean(np.abs(z_c17[:, ~const_mask_c17]) > 12.0)), 4),
        "top_15_shifted_dims_after_symlog_zscore": top_shifted_features,
        "cic17_constant_dims_nonzero_in_live": const_but_nonzero_live,
        "unscaled_actual_path": {k: v for k, v in diag_unscaled.items() if not k.startswith("per_step_")},
        "symlog_preprocessor_v2_path": {k: v for k, v in diag_scaled.items() if not k.startswith("per_step_")},
    }
    OUT_DIAG.write_text(json.dumps(diag, indent=2), encoding="utf-8")

    # 4. Generate 4 Authentic Charts from Measured Data
    plt.style.use("seaborn-v0_8-whitegrid")

    # Chart 1: 30-Min Traffic & Pipeline Timeline
    t_s = np.asarray(bench_30m["elapsed_s_samples"])
    fig, ax1 = plt.subplots(figsize=(10, 4.8), dpi=150)
    ax1.plot(t_s / 60.0, bench_30m["packets_samples"], label="Packets Received", color="#2563eb", linewidth=2)
    ax1.set_xlabel("Elapsed Session Time (minutes)")
    ax1.set_ylabel("Cumulative Packets", color="#2563eb")
    ax1.tick_params(axis="y", labelcolor="#2563eb")
    ax2 = ax1.twinx()
    ax2.plot(t_s / 60.0, bench_30m["flows_samples"], label="Completed Flows", color="#059669", linewidth=2)
    ax2.plot(t_s / 60.0, bench_30m["shadow_eval_samples"], label="Shadow Evaluations", color="#d97706", linestyle="--", linewidth=1.8)
    ax2.set_ylabel("Completed Flows / Shadow Evaluations", color="#059669")
    plt.title("TRINETRA Phase 6.6.1 (30-Min Wi-Fi): Packets, Completed Flows & Shadow Inference")
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", frameon=True)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_30min_traffic_and_pipeline_timeline.png")
    plt.close(fig)

    # Chart 2: 30-Min Resource & API Latency Stability
    fig, (ax_top, ax_bot) = plt.subplots(2, 1, figsize=(10, 6.2), dpi=150, sharex=True)
    ax_top.plot(t_s / 60.0, bench_30m["rss_mb_samples"], color="#7c3aed", linewidth=2, label="Backend RSS (MB)")
    ax_top.set_ylabel("Backend RSS (MB)", color="#7c3aed")
    ax_top_r = ax_top.twinx()
    ax_top_r.plot(t_s / 60.0, bench_30m["free_ram_gb_samples"], color="#0284c7", linewidth=1.8, linestyle="--", label="Host Free RAM (GB)")
    ax_top_r.axhline(0.40, color="#dc2626", linestyle=":", linewidth=1.2, label="Runtime Guard (0.40 GB)")
    ax_top_r.set_ylabel("Host Free RAM (GB)", color="#0284c7")
    ax_top.set_title("Backend Memory Footprint, Host Free RAM & API Polling Latency (1,800s)")
    l1, lb1 = ax_top.get_legend_handles_labels()
    l2, lb2 = ax_top_r.get_legend_handles_labels()
    ax_top.legend(l1 + l2, lb1 + lb2, loc="upper right", fontsize=8)

    ax_bot.plot(t_s / 60.0, bench_30m["api_latency_ms_samples"], color="#0f766e", linewidth=1.6, label="/live/status Latency (ms)")
    ax_bot.plot(t_s / 60.0, bench_30m["cpu_pct_samples"], color="#ea580c", linewidth=1.4, alpha=0.8, label="Process CPU (%)")
    ax_bot.set_xlabel("Elapsed Session Time (minutes)")
    ax_bot.set_ylabel("Latency (ms) / CPU (%)")
    ax_bot.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_30min_resource_and_latency_stability.png")
    plt.close(fig)

    # Chart 3: IPv4 vs IPv6 Feature Comparison
    fig, axes = plt.subplots(1, 3, figsize=(11.5, 4.2), dpi=150)
    cats = ["IPv4\n(n=3572 total)", "IPv6\n(n=3923 total)"]
    v4_h = ipv4_v6_comp["ipv4"]
    v6_h = ipv4_v6_comp["ipv6"]
    axes[0].bar(cats, [v4_h["udp_share"] * 100.0, v6_h["udp_share"] * 100.0], color=["#3b82f6", "#8b5cf6"], width=0.5)
    axes[0].set_title("UDP Protocol Share (%)")
    axes[0].set_ylim(0, 100)
    axes[1].bar(cats, [v4_h["zero_tcp_flags_fraction"] * 100.0, v6_h["zero_tcp_flags_fraction"] * 100.0], color=["#3b82f6", "#8b5cf6"], width=0.5)
    axes[1].set_title("Flows with Zero TCP Flags (%)")
    axes[1].set_ylim(0, 100)
    axes[2].bar(cats, [v4_h["byte_count"]["mean"] / 1024.0, v6_h["byte_count"]["mean"] / 1024.0], color=["#3b82f6", "#8b5cf6"], width=0.5)
    axes[2].set_title("Mean Flow Volume (KB)")
    fig.suptitle("Observed Authorized Wi-Fi Flows: IPv4 vs IPv6 Behavioral Distribution")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_ipv4_vs_ipv6_distribution_comparison.png")
    plt.close(fig)

    # Chart 4: Domain Shift Raw Unscaled vs Symlog+Preprocessor_v2 Diagnostic
    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(11.5, 4.4), dpi=150)
    bins = np.linspace(0.0, 1.0, 26)
    ax_l.hist(diag_unscaled["per_step_f3_probs"], bins=bins, alpha=0.72, color="#dc2626", label="Unscaled Live Path (Actual)")
    ax_l.hist(diag_scaled["per_step_f3_probs"], bins=bins, alpha=0.72, color="#059669", label="With symlog + preprocessor_v2")
    ax_l.axvline(0.60, color="#1e293b", linestyle="--", linewidth=1.2, label="Alert Policy Threshold (0.60)")
    ax_l.set_title("F3_MoE Current Threat Prob Distribution (n=811 States)")
    ax_l.set_xlabel("Output Probability")
    ax_l.set_ylabel("Window Count")
    ax_l.legend(fontsize=8)

    bar_labels = ["Unscaled\n(Current Live)", "Symlog +\nPreproc v2", "Production\nWorld Model"]
    bar_vals = [
        diag_unscaled["final_fused_f3_prob"]["mean"],
        diag_scaled["final_fused_f3_prob"]["mean"],
        diag["production_best_model_risk"]["mean"],
    ]
    ax_r.bar(bar_labels, bar_vals, color=["#dc2626", "#059669", "#2563eb"], width=0.52)
    ax_r.set_ylim(0, 1.08)
    ax_r.set_title("Mean Output Across 811 Live 280-D Windows")
    ax_r.set_ylabel("Mean Score (Prob / Risk)")
    for i, v in enumerate(bar_vals):
        ax_r.text(i, v + 0.025, f"{v:.4f}", ha="center", fontsize=9, fontweight="bold")
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "04_domain_shift_raw_vs_symlog_diagnostics.png")
    plt.close(fig)

    print("[TASK 4 DIAGNOSTICS COMPLETE]", json.dumps({
        "states_analyzed": diag["states_analyzed"],
        "prod_risk_mean": diag["production_best_model_risk"]["mean"],
        "unscaled_e1_mean": diag["unscaled_actual_path"]["e1_sigmoid_prob"]["mean"],
        "unscaled_f3_mean": diag["unscaled_actual_path"]["final_fused_f3_prob"]["mean"],
        "scaled_e1_mean": diag["symlog_preprocessor_v2_path"]["e1_sigmoid_prob"]["mean"],
        "scaled_f3_mean": diag["symlog_preprocessor_v2_path"]["final_fused_f3_prob"]["mean"],
        "scaled_abstain_frac": diag["symlog_preprocessor_v2_path"]["abstention_fraction"],
        "ood_gt3_frac": diag["cic17_symlog_ood_gt3_fraction_per_state"],
        "charts": sorted([p.name for p in CHARTS_DIR.glob("*.png")]),
    }, indent=2))


if __name__ == "__main__":
    main()
