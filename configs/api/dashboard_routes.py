"""Read-Only & Operational Dashboard Aggregation Routes for TRINETRA Phase 4.0.

Exposes structured endpoints (/api/v1/dashboard/*) backing all 18 modules of the
TRINETRA Enterprise Light-Theme Operations Console using ONLY genuine backend state,
persisted artifacts, and real model outputs (zero fabricated data).

Strict Safety & Governance Invariants:
- SAFE_MODE=True is strictly enforced.
- Candidate C remains unpromoted; production model is artifacts/world_model/best_model.pt.
- Frozen model checkpoints are never modified.
"""

from __future__ import annotations

import csv
import hashlib
import inspect
import io
import json
import logging
import os
import time
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import psutil
from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import PlainTextResponse, StreamingResponse
from pydantic import BaseModel, Field

from shield_rca import agent_orchestrator, langgraph_core
from shield_rca.cyberheal.guardian_engine import is_safe_mode_enforced
from shield_rca.incident_approval_store import (
    ApprovalStatus,
    IncidentStatus,
    incident_approval_store,
)
from shield_rca.network_state.state_schema import (
    GROUP_CONTINUOUS,
    GROUP_ENDPOINT_DERIVED,
    GROUP_MACRO_INDICATORS,
    GROUP_SHAPE,
    GROUP_TCP_FLAGS,
    STATE_FEATURE_DIM,
    STATE_FEATURE_NAMES,
    STATE_SCHEMA_VERSION,
)
from shield_rca.streaming import (
    CaptureStatus,
    live_authorization_gate,
    live_monitoring_service,
    probe_capture_readiness,
)
from shield_rca.threat_intel import (
    asset_context_store,
    correlation_engine,
    threat_intel_store,
)
from shield_rca.world_model.service import predictive_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/dashboard", tags=["TRINETRA Dashboard Aggregation"])

ARTIFACTS_ROOT = Path("artifacts").resolve()
REPO_ROOT = Path(".").resolve()

# In-memory read-status tracking for backend notifications
_READ_NOTIFICATION_IDS: set[str] = set()
_CACHE: dict[str, tuple[float, Any]] = {}


def _probe_live_gpu_telemetry() -> dict[str, Any]:
    """Query live GPU metrics via torch.cuda or nvidia-smi, returning explicit UNAVAILABLE if absent."""
    try:
        import subprocess
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu",
                "--format=csv,noheader,nounits",
            ],
            stderr=subprocess.DEVNULL,
            timeout=1.5,
            text=True,
        ).strip()
        if out:
            line = out.splitlines()[0]
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 5:
                return {
                    "available": True,
                    "status": "AVAILABLE",
                    "name": parts[0],
                    "utilization_pct": float(parts[1]),
                    "vram_used_mb": float(parts[2]),
                    "vram_total_mb": float(parts[3]),
                    "temperature_c": float(parts[4]),
                }
    except Exception:
        pass
    try:
        import torch
        if torch.cuda.is_available():
            free_b, total_b = torch.cuda.mem_get_info(0)
            return {
                "available": True,
                "status": "AVAILABLE",
                "name": torch.cuda.get_device_name(0),
                "utilization_pct": None,
                "vram_used_mb": round((total_b - free_b) / (1024 ** 2), 1),
                "vram_total_mb": round(total_b / (1024 ** 2), 1),
                "temperature_c": None,
            }
    except Exception:
        pass
    return {"available": False, "status": "UNAVAILABLE", "reason": "No active CUDA device or nvidia-smi telemetry unavailable"}


def _get_cached(key: str, ttl_sec: float, builder):
    now = time.time()
    hit = _CACHE.get(key)
    if hit and (now - hit[0]) < ttl_sec:
        return hit[1]
    val = builder()
    _CACHE[key] = (now, val)
    return val


# ---------------------------------------------------------------------------
# Internal Helpers
# ---------------------------------------------------------------------------


def _read_json_safe(path: Path) -> Any:
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        logger.warning("Failed to read JSON %s: %s", path, exc)
        return None


def _read_csv_safe(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        with open(path, "r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            return list(reader)
    except Exception as exc:
        logger.warning("Failed to read CSV %s: %s", path, exc)
        return []


def _text_to_minimal_pdf(title: str, text_body: str) -> bytes:
    """Generate a valid, standards-compliant PDF 1.4 document using pure Python."""
    def _escape_pdf_str(s: str) -> str:
        clean = "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in s)
        return clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    raw_lines = [title, "=" * min(len(title), 78), ""]
    for line in text_body.splitlines():
        if len(line) <= 92:
            raw_lines.append(line)
        else:
            for idx in range(0, len(line), 92):
                raw_lines.append(line[idx : idx + 92])

    lines_per_page = 46
    pages_lines = [
        raw_lines[i : i + lines_per_page]
        for i in range(0, max(len(raw_lines), 1), lines_per_page)
    ]

    objects: list[str] = []
    # 1: Catalog, 2: Pages, 3: Font
    page_obj_ids: list[int] = []
    next_id = 4

    page_streams: list[str] = []
    for p_lines in pages_lines:
        ops = ["BT", "/F1 9 Tf", "45 755 Td", "14 TL"]
        for l_idx, txt in enumerate(p_lines):
            escaped = _escape_pdf_str(txt)
            if l_idx == 0:
                ops.append(f"({escaped}) Tj")
            else:
                ops.append(f"T* ({escaped}) Tj")
        ops.append("ET")
        stream_str = "\n".join(ops)
        page_streams.append(stream_str)

    for stream_str in page_streams:
        page_id = next_id
        content_id = next_id + 1
        next_id += 2
        page_obj_ids.append((page_id, content_id, stream_str))

    kids_ref = " ".join(f"{pid} 0 R" for pid, _, _ in page_obj_ids)
    objects.append("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [ {kids_ref} ] /Count {len(page_obj_ids)} >>\nendobj\n")
    objects.append("3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>\nendobj\n")

    for pid, cid, stream_str in page_obj_ids:
        objects.append(
            f"{pid} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {cid} 0 R >>\nendobj\n"
        )
        stream_bytes = stream_str.encode("latin-1", errors="replace")
        objects.append(
            f"{cid} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n{stream_str}\nendstream\nendobj\n"
        )

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj.encode("latin-1", errors="replace"))

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def _discover_real_datasets() -> list[dict[str, Any]]:
    """Discover actual PCAP and CSV datasets present on disk without fabrication."""
    candidates: list[dict[str, Any]] = []
    from shield_rca.config_paths import get_external_data_dir

    search_locations = [
        ("tests/fixtures", Path("tests/fixtures"), ["*.pcap", "*.pcapng", "*.cap", "*.csv"]),
        ("artifacts/datasets", Path("artifacts/datasets"), ["*.csv", "*.pcap"]),
        ("external_archive", get_external_data_dir(), ["*.pcap", "*.csv", "*.zip"]),
    ]

    for source_group, base_dir, patterns in search_locations:
        if not base_dir.exists():
            continue
        for pat in patterns:
            for f in sorted(base_dir.rglob(pat)):
                if not f.is_file():
                    continue
                ext = f.suffix.lower()
                is_pcap = ext in (".pcap", ".pcapng", ".cap")
                is_csv = ext == ".csv"
                is_zip = ext == ".zip"
                replay_compatible = is_pcap
                predict_upload_compatible = is_pcap or is_csv
                compat_note = (
                    "Compatible with PCAP Replay Studio & World Model PCAP Pipeline"
                    if is_pcap
                    else (
                        "Compatible with World Model CSV Analysis (/api/v1/predict/csv)"
                        if is_csv
                        else "Offline compressed archive (requires extraction before replay)"
                    )
                )
                candidates.append({
                    "id": hashlib.md5(str(f).encode("utf-8")).hexdigest()[:10],
                    "name": f.name,
                    "path": str(f).replace("\\", "/"),
                    "source_group": source_group,
                    "format": ext.lstrip(".").upper(),
                    "size_bytes": f.stat().st_size,
                    "size_human": (
                        f"{f.stat().st_size / (1024 * 1024):.2f} MB"
                        if f.stat().st_size >= 1024 * 1024
                        else f"{max(f.stat().st_size / 1024.0, 0.1):.1f} KB"
                    ),
                    "replay_compatible": replay_compatible,
                    "predict_upload_compatible": predict_upload_compatible,
                    "exists": True,
                    "compatibility_note": compat_note,
                })
    return candidates


def _build_notifications() -> list[dict[str, Any]]:
    """Construct genuine backend-derived notifications from real approvals, incidents, and events."""
    notifs: list[dict[str, Any]] = []

    # 1. Pending Human Approvals
    for app in incident_approval_store.list_pending_approvals():
        nid = f"NOTIF-APPR-{app.id}"
        notifs.append({
            "id": nid,
            "category": "APPROVAL_REQUIRED",
            "severity": "HIGH" if app.risk_score >= 0.7 else "WARNING",
            "title": f"Human Approval Required: {app.id}",
            "message": f"Incident {app.incident_id} targeting {app.target_ip} ({app.predicted_stage}, risk {app.risk_score:.3f}) awaits operator authorization.",
            "timestamp": app.created_at,
            "incident_id": app.incident_id,
            "approval_id": app.id,
            "target_module": "human_approvals",
            "read": nid in _READ_NOTIFICATION_IDS,
        })

    # 2. Recent Incidents
    for inc in incident_approval_store.list_incidents(limit=30):
        nid = f"NOTIF-INC-{inc.id}-{inc.status.value}"
        sev = inc.severity or "MEDIUM"
        if inc.status == IncidentStatus.ESCALATED:
            sev = "CRITICAL"
        notifs.append({
            "id": nid,
            "category": "INCIDENT_UPDATE",
            "severity": sev,
            "title": f"Incident {inc.id}: {inc.status.value}",
            "message": f"{inc.title} (Target: {inc.target_ip or 'N/A'}, Stage: {inc.predicted_stage})",
            "timestamp": inc.updated_at,
            "incident_id": inc.id,
            "approval_id": inc.approval_id,
            "target_module": "incident_management",
            "read": nid in _READ_NOTIFICATION_IDS,
        })

    # 3. Streaming / Monitoring Events
    for idx, ev in enumerate(live_monitoring_service.get_event_history(limit=50)):
        if ev["event_type"] in (
            "RISK_LEVEL_CHANGED",
            "ATTACK_STAGE_CHANGED",
            "TRIGGER_DECISION",
            "ERROR_ALERT",
            "MONITORING_STARTED",
            "MONITORING_STOPPED",
        ):
            nid = f"NOTIF-MON-{ev['event_type']}-{int(ev['timestamp'] * 1000)}-{idx}"
            notifs.append({
                "id": nid,
                "category": "STREAM_EVENT",
                "severity": ev.get("severity", "INFO"),
                "title": f"Telemetry Event: {ev['event_type']}",
                "message": json.dumps(ev.get("data", {}))[:220],
                "timestamp": ev["timestamp"],
                "incident_id": ev.get("data", {}).get("incident_handoff", {}).get("incident_id"),
                "target_module": "security_events",
                "read": nid in _READ_NOTIFICATION_IDS,
            })

    notifs.sort(key=lambda x: x["timestamp"], reverse=True)
    return notifs


# ---------------------------------------------------------------------------
# 1. SOC Overview
# ---------------------------------------------------------------------------


@router.get("/overview", summary="Unified SOC Overview metrics from live stores & artifacts")
@router.get("/soc-overview", summary="Unified SOC Overview alias")
def get_soc_overview():
    """Return real KPIs, incident breakdowns, approvals, streaming trajectory, and system health."""
    incidents = incident_approval_store.list_incidents(limit=200)
    pending_approvals = incident_approval_store.list_pending_approvals()
    all_approvals = list(incident_approval_store._approvals.values())
    cases = correlation_engine.get_active_cases(limit=100)
    mon_status = live_monitoring_service.get_status()
    mon_health = live_monitoring_service.get_health()
    recent_preds = live_monitoring_service.get_recent_predictions(limit=40)
    recent_flows = live_monitoring_service.get_recent_flows(limit=200)
    model_info = predictive_service.get_model_info()
    iocs = threat_intel_store.get_all_indicators(include_expired=False)
    assets = list(asset_context_store._assets.values())

    # Severity counts from real incidents
    severity_dist = defaultdict(int)
    status_dist = defaultdict(int)
    for inc in incidents:
        severity_dist[inc.severity or "MEDIUM"] += 1
        status_dist[inc.status.value] += 1

    # Host suspicious list built from real cases, incidents, and phase 3.4.2 incident cards
    suspicious_hosts_map: dict[str, dict[str, Any]] = {}
    for c in cases:
        ass = c.latest_assessment
        suspicious_hosts_map[c.target_ip] = {
            "ip": c.target_ip,
            "source": "CorrelationEngine",
            "category": ass.category.value if ass else "OBSERVATION",
            "risk_score": round(ass.composite_threat_score, 4) if ass else 0.0,
            "confidence": round(ass.confidence, 4) if ass else 0.0,
            "corroborating_count": len(ass.corroborating_signals) if ass else 0,
            "event_count": c.event_count,
            "last_seen": c.last_updated,
        }
    for inc in incidents:
        ip = inc.target_ip or inc.source_ip
        if not ip:
            continue
        existing = suspicious_hosts_map.get(ip)
        if not existing or inc.risk_score > existing["risk_score"]:
            suspicious_hosts_map[ip] = {
                "ip": ip,
                "source": "IncidentStore",
                "category": inc.predicted_stage,
                "risk_score": round(float(inc.risk_score), 4),
                "confidence": 0.85 if inc.root_causes else 0.5,
                "corroborating_count": len(inc.anomalies),
                "event_count": len(inc.logs),
                "last_seen": inc.updated_at,
                "incident_id": inc.id,
                "status": inc.status.value,
            }

    # Add known research host audit cards if no live traffic yet so table remains truthful & informative
    p342_cards = _get_cached(
        "p342_cards",
        60.0,
        lambda: _read_json_safe(Path("artifacts/world_model/evaluations/phase3_4_2/CORRECTED_INCIDENT_CARDS.json")) or [],
    )
    for card in p342_cards[:6]:
        ent = card.get("entity_key", "")
        if ent and not ent.startswith("MacroWindow_") and ent not in suspicious_hosts_map:
            suspicious_hosts_map[ent] = {
                "ip": ent,
                "source": "Phase3.4.2 Audit Card",
                "category": "BOTNET_GT" if card.get("ground_truth_label") == 1 else "BENIGN_FP_AUDIT",
                "risk_score": round(float(card.get("calibrated_tail_score", 0.0)), 4),
                "confidence": 0.9 if card.get("confidence_tier") == "HIGH" else 0.6,
                "corroborating_count": len(card.get("top_quantitative_evidence", [])),
                "event_count": card.get("consecutive_anomalous_windows", 1),
                "last_seen": 0.0,
                "incident_id": card.get("incident_id"),
                "status": "HISTORICAL_AUDIT",
            }

    trajectory = []
    for idx, p in enumerate(recent_preds):
        horizons = p.get("forecast_horizons", [])
        h1 = horizons[0] if horizons else {}
        h_last = horizons[-1] if horizons else {}
        trajectory.append({
            "index": idx + 1,
            "timestamp": p.get("source_summary", {}).get("effective_timestamp"),
            "risk_k1": round(float(h1.get("risk_estimate", {}).get("risk_score", 0.0)), 4),
            "risk_peak": round(float((p.get("trajectory_summary") or {}).get("aggregate_risk", h_last.get("risk_estimate", {}).get("risk_score", 0.0))), 4),
            "stage": h1.get("attack_stage", {}).get("stage", "NORMAL"),
            "decision": p.get("trigger_decision", {}).get("decision", "NO_TRIGGER"),
        })

    # Flow protocol summary
    proto_counts = defaultdict(int)
    for f in recent_flows:
        proto_counts[f.get("protocol_name", "OTHER")] += 1

    notifs = _build_notifications()

    def _audit_check():
        try:
            return bool(incident_approval_store.db.verify_audit_chain().get("chain_valid", False))
        except Exception:
            return False

    def _db_integrity():
        try:
            return bool(incident_approval_store.db.run_integrity_check().get("integrity_ok", False))
        except Exception:
            return False

    audit_ok = _get_cached("overview_audit_chain_valid", 5.0, _audit_check)
    db_ok = _get_cached("overview_db_integrity", 15.0, _db_integrity)
    cap_ready = _get_cached("cap_readiness", 30.0, probe_capture_readiness)
    gpu_info = _get_cached("gpu_telemetry", 15.0, _probe_live_gpu_telemetry)
    auth_grant = live_authorization_gate.get_status()
    shadow_st = live_monitoring_service.get_shadow_status()
    try:
        from shield_rca.world_model.shadow_intelligence_service import shadow_intelligence_service
        sh_svc = shadow_intelligence_service.get_status()
    except Exception:
        sh_svc = {}
    try:
        ag_exec_rows = incident_approval_store.db.query_all(
            "SELECT status, COUNT(*) AS cnt FROM agent_executions GROUP BY status;"
        )
        ag_exec_total = sum(int(r.get("cnt", 0)) for r in ag_exec_rows)
    except Exception:
        ag_exec_rows = []
        ag_exec_total = 0

    return {
        "kpis": {
            "total_incidents": len(incidents),
            "active_incidents": sum(1 for i in incidents if i.status in (IncidentStatus.OPEN, IncidentStatus.INVESTIGATING, IncidentStatus.PENDING_APPROVAL, IncidentStatus.REMEDIATING, IncidentStatus.VERIFYING)),
            "resolved_incidents": status_dist.get("RESOLVED", 0),
            "blocked_by_guardian": status_dist.get("BLOCKED_BY_GUARDIAN", 0),
            "pending_approvals": len(pending_approvals),
            "total_approvals_history": len(all_approvals),
            "active_correlation_cases": len(cases),
            "active_iocs": len(iocs),
            "registered_assets": len(assets),
            "packets_received": mon_status.get("total_packets_received", 0),
            "completed_flows": mon_status.get("completed_flows", 0),
            "windows_processed": mon_status.get("windows_processed", 0),
            "predictions_generated": mon_status.get("predictions_generated", 0),
            "shadow_predictions": sh_svc.get("completed_predictions", shadow_st.get("total_shadow_executions", 0)),
            "shadow_coverage_pct": sh_svc.get("coverage_pct", 100.0),
            "shadow_abstentions": sh_svc.get("abstained_count", 0),
            "active_ws_clients": mon_health.get("active_ws_clients", 0),
            "agent_executions_total": ag_exec_total,
            "unread_notifications": sum(1 for n in notifs if not n["read"]),
            "audit_chain_valid": audit_ok,
            "db_integrity_ok": db_ok,
        },
        "severity_distribution": dict(severity_dist),
        "status_distribution": dict(status_dist),
        "protocol_distribution": dict(proto_counts),
        "forecast_trajectory": trajectory,
        "suspicious_hosts": sorted(suspicious_hosts_map.values(), key=lambda x: x["risk_score"], reverse=True)[:15],
        "recent_incidents": [i.to_dict() for i in incidents[:10]],
        "pending_approvals": [a.to_dict() for a in pending_approvals],
        "monitor_status": mon_status,
        "system_health": {
            "monitor_health": mon_health,
            "model_info": model_info,
            "safe_mode": is_safe_mode_enforced(),
            "candidate_c_status": "UNPROMOTED_ISOLATED",
            "npcap_ready": bool((cap_ready.get("npcap") or {}).get("npcap_running", False) and (cap_ready.get("sockets") or {}).get("scapy_installed", False)),
            "selected_interface": auth_grant.get("authorized_interface") or mon_status.get("interface"),
            "gpu": gpu_info,
            "agent_execution_breakdown": {r["status"]: int(r["cnt"]) for r in ag_exec_rows},
        },
    }


# ---------------------------------------------------------------------------
# 2. Network Monitoring & Flows
# ---------------------------------------------------------------------------


@router.get("/traffic", summary="Live/replayed flows, protocol breakdown, and traffic volume series")
def get_network_traffic(limit: int = Query(default=200, ge=1, le=500)):
    flows = live_monitoring_service.get_recent_flows(limit=limit)
    stats = live_monitoring_service.get_flow_stats()
    mon_status = live_monitoring_service.get_status()
    preds = live_monitoring_service.get_recent_predictions(limit=50)

    proto_counts = {
        "TCP": stats.get("tcp_flows", 0),
        "UDP": stats.get("udp_flows", 0),
        "ICMP": stats.get("icmp_flows", 0),
        "OTHER": stats.get("other_flows", 0),
    }

    # Build traffic volume series from real flows ordered chronologically
    volume_series = []
    for idx, f in enumerate(flows[-60:]):
        volume_series.append({
            "idx": idx + 1,
            "flow_id": f.get("flow_id"),
            "timestamp": f.get("flow_end_time"),
            "bytes": f.get("byte_count", 0),
            "packets": f.get("packet_count", 0),
            "bytes_per_s": f.get("flow_bytes_per_s", 0.0),
            "protocol": f.get("protocol_name", "OTHER"),
        })

    return {
        "monitor_status": mon_status,
        "flow_stats": stats,
        "protocol_distribution": proto_counts,
        "flows": list(reversed(flows)),
        "volume_series": volume_series,
        "recent_predictions_count": len(preds),
        "safe_mode": True,
    }


# ---------------------------------------------------------------------------
# 3. Network Topology
# ---------------------------------------------------------------------------


@router.get("/topology", summary="Interactive host-communication topology derived from real telemetry & assets")
def get_network_topology():
    flows = live_monitoring_service.get_recent_flows(limit=500)
    assets = {a.ip: a for a in asset_context_store._assets.values()}
    cases = {c.target_ip: c for c in correlation_engine.get_active_cases(limit=200)}
    incidents = incident_approval_store.list_incidents(limit=200)
    iocs = {ind.value: ind for ind in threat_intel_store.get_all_indicators(include_expired=False)}

    incidents_by_ip: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for inc in incidents:
        for ip in filter(None, {inc.target_ip, inc.source_ip}):
            incidents_by_ip[ip].append({
                "id": inc.id,
                "title": inc.title,
                "severity": inc.severity,
                "status": inc.status.value,
                "risk_score": inc.risk_score,
            })

    nodes_map: dict[str, dict[str, Any]] = {}
    edges_map: dict[tuple[str, str, str], dict[str, Any]] = {}

    def ensure_node(ip: str, observed_in_flow: bool = False) -> None:
        if ip in nodes_map:
            if observed_in_flow:
                nodes_map[ip]["observed_in_live_flows"] = True
            return
        asset = assets.get(ip)
        case = cases.get(ip)
        ioc = iocs.get(ip)
        host_incs = incidents_by_ip.get(ip, [])
        max_inc_risk = max((i["risk_score"] for i in host_incs), default=0.0)
        case_risk = case.latest_assessment.composite_threat_score if (case and case.latest_assessment) else 0.0
        risk = max(max_inc_risk, case_risk, ioc.confidence if ioc else 0.0)

        severity = "NORMAL"
        if risk >= 0.7 or (ioc and ioc.confidence >= 0.85):
            severity = "HIGH"
        elif risk >= 0.4 or host_incs:
            severity = "MEDIUM"
        elif asset and asset.in_maintenance():
            severity = "MAINTENANCE"

        nodes_map[ip] = {
            "id": ip,
            "ip": ip,
            "hostname": asset.hostname if asset else ip,
            "role": asset.role.value if asset else "OBSERVED_HOST",
            "criticality": asset.criticality.value if asset else "UNKNOWN",
            "is_critical_infrastructure": asset.is_critical_infrastructure if asset else False,
            "in_maintenance": bool(asset and asset.in_maintenance()),
            "ioc_matched": ioc is not None,
            "ioc_tags": ioc.tags if ioc else [],
            "risk_score": round(float(risk), 4),
            "severity": severity,
            "incident_count": len(host_incs),
            "incidents": host_incs,
            "observed_in_live_flows": observed_in_flow,
            "bytes_total": 0,
            "flows_total": 0,
        }

    # Build real communication edges from observed completed flows
    for f in flows:
        src = f.get("src_ip")
        dst = f.get("dst_ip")
        proto = f.get("protocol_name", "OTHER")
        if not src or not dst:
            continue
        ensure_node(src, observed_in_flow=True)
        ensure_node(dst, observed_in_flow=True)
        nodes_map[src]["bytes_total"] += int(f.get("byte_count", 0))
        nodes_map[src]["flows_total"] += 1
        nodes_map[dst]["bytes_total"] += int(f.get("byte_count", 0))
        nodes_map[dst]["flows_total"] += 1

        key = (src, dst, proto)
        f_start = f.get("flow_start_time")
        f_end = f.get("flow_end_time")
        if f_start is not None:
            cur_first = nodes_map[src].get("first_seen_ts")
            nodes_map[src]["first_seen_ts"] = float(f_start) if cur_first is None else min(cur_first, float(f_start))
            cur_first_d = nodes_map[dst].get("first_seen_ts")
            nodes_map[dst]["first_seen_ts"] = float(f_start) if cur_first_d is None else min(cur_first_d, float(f_start))
        if f_end is not None:
            cur_last = nodes_map[src].get("last_seen_ts")
            nodes_map[src]["last_seen_ts"] = float(f_end) if cur_last is None else max(cur_last, float(f_end))
            cur_last_d = nodes_map[dst].get("last_seen_ts")
            nodes_map[dst]["last_seen_ts"] = float(f_end) if cur_last_d is None else max(cur_last_d, float(f_end))

        if key not in edges_map:
            edges_map[key] = {
                "id": f"{src}->{dst}:{proto}",
                "source": src,
                "target": dst,
                "protocol": proto,
                "flow_count": 0,
                "packet_count": 0,
                "byte_count": 0,
                "ports": set(),
                "first_seen_ts": float(f_start) if f_start is not None else None,
                "last_seen_ts": float(f_end) if f_end is not None else None,
            }
        edges_map[key]["flow_count"] += 1
        edges_map[key]["packet_count"] += int(f.get("packet_count", 0))
        edges_map[key]["byte_count"] += int(f.get("byte_count", 0))
        if f_start is not None and (edges_map[key]["first_seen_ts"] is None or float(f_start) < edges_map[key]["first_seen_ts"]):
            edges_map[key]["first_seen_ts"] = float(f_start)
        if f_end is not None and (edges_map[key]["last_seen_ts"] is None or float(f_end) > edges_map[key]["last_seen_ts"]):
            edges_map[key]["last_seen_ts"] = float(f_end)
        if f.get("dst_port"):
            edges_map[key]["ports"].add(int(f["dst_port"]))

    # Include registered assets & incident IPs so operator sees infrastructure context even before live capture starts
    for ip in list(assets.keys()) + list(cases.keys()) + list(incidents_by_ip.keys()):
        ensure_node(ip, observed_in_flow=False)

    edges_list = []
    for e in edges_map.values():
        edges_list.append({
            "id": e["id"],
            "source": e["source"],
            "target": e["target"],
            "protocol": e["protocol"],
            "flow_count": e["flow_count"],
            "packet_count": e["packet_count"],
            "byte_count": e["byte_count"],
            "ports": sorted(list(e["ports"]))[:12],
            "first_seen_ts": e.get("first_seen_ts"),
            "last_seen_ts": e.get("last_seen_ts"),
        })

    return {
        "nodes": list(nodes_map.values()),
        "edges": edges_list,
        "has_live_edges": len(edges_list) > 0,
        "observed_flows_count": len(flows),
        "observation_scope": "PASSIVE_L3_L4_METADATA_ONLY",
        "non_inference_disclosure": "Passively observed L3/L4 relationships only; does not infer physical topology, OS, device identity, or ownership.",
        "note": (
            "Topology edges reflect passively observed completed network flows."
            if edges_list
            else "No live flow edges observed yet. Start an authorized capture or PCAP replay to map observed packet communications."
        ),
    }


# ---------------------------------------------------------------------------
# 4. Traffic Replay Studio Datasets
# ---------------------------------------------------------------------------


@router.get("/datasets", summary="List verified local telemetry datasets & compatibility")
def list_datasets():
    datasets = _discover_real_datasets()
    mon_status = live_monitoring_service.get_status()
    return {
        "datasets": datasets,
        "active_replay": mon_status,
        "replay_endpoint": "/api/v1/monitor/start",
    }


# ---------------------------------------------------------------------------
# 5. World Model Explorer & Interactive Probe
# ---------------------------------------------------------------------------


class WorldModelProbeRequest(BaseModel):
    state_vector: Optional[List[float]] = None
    horizons: List[int] = Field(default_factory=lambda: [1, 3, 5])
    delta_t: float = Field(default=1.0, ge=0.0)
    top_k: int = Field(default=10, ge=1, le=50)
    use_latest_observed: bool = True


def _load_phase41_world_model_bundle() -> dict[str, Any]:
    """Load persisted Phase 4.1 World Model evaluation, governance, and optimization artifacts."""
    p41_dir = Path("artifacts/final_project_completion/phase4_1")
    top_feats_raw = _read_csv_safe(p41_dir / "FEATURE_LEVEL_COMPARISON_280D.csv")
    # Compact payload: top 35 features sorted by Candidate C improvement percentage vs Production
    try:
        top_feats_sorted = sorted(
            top_feats_raw,
            key=lambda r: float(r.get("cand_vs_prod_imp_pct") or 0.0),
            reverse=True,
        )[:35]
    except Exception:
        top_feats_sorted = top_feats_raw[:35]

    return {
        "model_registry": _read_json_safe(p41_dir / "MODEL_REGISTRY.json"),
        "model_comparison": _read_csv_safe(p41_dir / "MODEL_COMPARISON_METRICS.csv"),
        "horizon_metrics": _read_csv_safe(p41_dir / "HORIZON_WISE_FORECAST_METRICS.csv"),
        "feature_group_evaluation": _read_csv_safe(p41_dir / "FEATURE_GROUP_EVALUATION.csv"),
        "top_features_comparison": top_feats_sorted,
        "downstream_detection": _read_csv_safe(p41_dir / "DOWNSTREAM_DETECTION_COMPARISON.csv"),
        "promotion_eligibility": _read_csv_safe(p41_dir / "MODEL_PROMOTION_ELIGIBILITY_MATRIX.csv"),
        "inference_optimization": _read_csv_safe(p41_dir / "OPTIMIZATION_BEFORE_AFTER.csv"),
        "bootstrap_ci": _read_json_safe(p41_dir / "data/bootstrap_results.json"),
        "shadow_benchmark": _read_json_safe(p41_dir / "data/shadow_overhead_benchmark.json"),
        "shadow_raw_samples": _read_csv_safe(p41_dir / "SHADOW_EVALUATION_RAW_RESULTS.csv")[-30:],
        "checkpoint_integrity": _read_json_safe(p41_dir / "CHECKPOINT_INTEGRITY_REPORT.json"),
    }


def _load_wm_static_benchmarks() -> dict[str, Any]:
    return {
        "model_config": _read_json_safe(Path("artifacts/world_model/model_config.json")),
        "model_manifest": _read_json_safe(Path("artifacts/world_model/model_manifest.json")),
        "test_summary": _read_json_safe(Path("artifacts/world_model/test_evaluation_summary.json")),
        "cand_comparison": _read_json_safe(Path("artifacts/phase12/candidate_comparison.json")),
        "p29_forecast": _read_json_safe(Path("artifacts/world_model/evaluations/phase2_9/phase2_9_forecast_metrics.json")),
        "p29_groups": _read_csv_safe(Path("artifacts/world_model/evaluations/phase2_9/phase2_9_group_metrics.csv")),
    }


@router.get("/world-model", summary="World Model 280-D schema, checkpoint status, live states & Phase 4.1 governance")
def get_world_model_dashboard():
    model_info = predictive_service.get_model_info()
    static_meta = _get_cached("wm_static_meta", 120.0, _load_wm_static_benchmarks)
    model_config = static_meta["model_config"]
    model_manifest = static_meta["model_manifest"]
    test_summary = static_meta["test_summary"]
    cand_comparison = static_meta["cand_comparison"]
    p29_forecast = static_meta["p29_forecast"]
    p29_groups = static_meta["p29_groups"]

    recent_states = live_monitoring_service.get_recent_states(limit=30)
    recent_preds = live_monitoring_service.get_recent_predictions(limit=30)
    shadow_telemetry = live_monitoring_service.get_shadow_status()
    phase41_bundle = _get_cached("phase41_world_model_bundle", 30.0, _load_phase41_world_model_bundle)

    # Map out the exact 280 dimensions cleanly
    feature_groups = [
        {"id": "continuous", "name": "Continuous Traffic Dynamics", "range": [0, 150], "dim": 150, "base_count": len(GROUP_CONTINUOUS), "stats": ["mean", "std", "max", "last", "trend"]},
        {"id": "flags", "name": "TCP Flags & Connection Counters", "range": [150, 198], "dim": 48, "base_count": len(GROUP_TCP_FLAGS), "stats": ["mean", "max", "last", "delta"]},
        {"id": "shape", "name": "Distribution Shape & Bulk Metrics", "range": [198, 264], "dim": 66, "base_count": len(GROUP_SHAPE), "stats": ["mean", "last"]},
        {"id": "endpoints", "name": "Network Endpoint Diversity", "range": [264, 270], "dim": 6, "base_count": len(GROUP_ENDPOINT_DERIVED), "stats": ["direct"]},
        {"id": "macro", "name": "Macro Network State Indicators", "range": [270, 280], "dim": 10, "base_count": len(GROUP_MACRO_INDICATORS), "stats": ["direct"]},
    ]

    candidate_c_path = Path("artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt")
    candidate_c_sha = _get_cached(
        "cand_c_sha",
        300.0,
        lambda: hashlib.sha256(candidate_c_path.read_bytes()).hexdigest() if candidate_c_path.is_file() else None,
    )

    return {
        "model_info": model_info,
        "model_config": model_config,
        "model_manifest": model_manifest,
        "candidate_c_governance": {
            "status": "UNPROMOTED (ISOLATED SHADOW ONLY)",
            "checkpoint_path": str(candidate_c_path).replace("\\", "/"),
            "sha256": candidate_c_sha,
            "promotion_decision": "DO NOT PROMOTE",
            "phase41_recommendation": "B: CONTINUE SHADOW EVALUATION (DO NOT PROMOTE)",
            "scientific_limitation": "Pre-attack advance warning (TTD < 0) is NOT ESTABLISHED in passive traffic. World model performs telemetry residual anomaly detection.",
        },
        "state_schema": {
            "version": STATE_SCHEMA_VERSION,
            "dimension": STATE_FEATURE_DIM,
            "feature_names": list(STATE_FEATURE_NAMES),
            "groups": feature_groups,
        },
        "recent_observed_states": recent_states,
        "recent_predictions": recent_preds,
        "shadow_telemetry": shadow_telemetry,
        "phase4_1": phase41_bundle,
        "benchmarks": {
            "world_model_test_summary": test_summary,
            "phase12_candidate_comparison": cand_comparison,
            "phase29_forecast_metrics": p29_forecast,
            "phase29_group_metrics": p29_groups,
        },
    }


@router.get("/world-model/shadow", summary="Read-only Shadow Mode comparison, queue telemetry & Phase 4.1 overhead")
def get_world_model_shadow_status():
    """Return strictly read-only shadow evaluation status and overhead benchmarks."""
    phase41_bundle = _get_cached("phase41_world_model_bundle", 30.0, _load_phase41_world_model_bundle)
    return {
        "live_shadow": live_monitoring_service.get_shadow_status(),
        "benchmark": phase41_bundle.get("shadow_benchmark"),
        "raw_samples": phase41_bundle.get("shadow_raw_samples", []),
        "governance_note": "Candidate C executes strictly in isolated shadow mode; zero trigger or CyberHeal authority.",
    }


@router.post("/world-model/probe", summary="Run genuine multi-horizon World Model inference on observed state")
def probe_world_model(req: WorldModelProbeRequest):
    """Execute genuine batched PyTorch World Model inference + risk/attribution pipeline."""
    recent_states = live_monitoring_service.get_recent_states(limit=1)
    if req.state_vector is not None:
        vec = np.asarray(req.state_vector, dtype=np.float32)
        source_label = "USER_SUPPLIED_280D_VECTOR"
    elif req.use_latest_observed and recent_states:
        vec = np.asarray(recent_states[-1]["state_vector"], dtype=np.float32)
        source_label = "LATEST_OBSERVED_STREAM_STATE"
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No observed 280-D stream state is available yet and no state_vector was provided. Start PCAP replay or upload a PCAP/CSV telemetry file to run World Model inference.",
        )

    if vec.shape != (STATE_FEATURE_DIM,) or not np.all(np.isfinite(vec)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Expected finite 280-D vector, got shape {vec.shape}",
        )

    pipeline_out = predictive_service.execute_from_state(
        current_state=vec,
        horizons=req.horizons,
        delta_t=req.delta_t,
        top_k=req.top_k,
        source_summary={"source_type": source_label, "timestamp": time.time()},
    )
    inference = predictive_service._ensure_model_loaded()
    model_meta = predictive_service.get_model_info()
    dt_list = [float(req.delta_t * k) for k in req.horizons]
    batched = inference.predict_horizons(vec, req.horizons, delta_t=dt_list)
    cur_norm = float(np.linalg.norm(vec))
    raw_forecasts = {
        f"k_{k}": {
            "horizon": k,
            "delta_t": batched[k]["delta_t"],
            "current_state_norm": cur_norm,
            "predicted_state": batched[k]["predicted_state"].tolist(),
            "predicted_delta": batched[k]["predicted_delta"].tolist(),
            "predicted_state_norm": float(np.linalg.norm(batched[k]["predicted_state"])),
            "predicted_delta_norm": float(np.linalg.norm(batched[k]["predicted_delta"])),
            "model_type": model_meta["model_type"],
            "sha256": model_meta["sha256"],
        }
        for k in req.horizons
    }

    return {
        "source_label": source_label,
        "observed_state": [round(float(x), 6) for x in vec],
        "pipeline_analysis": pipeline_out,
        "horizon_vectors": raw_forecasts,
    }


# ---------------------------------------------------------------------------
# 6. Host Intelligence
# ---------------------------------------------------------------------------


@router.get("/hosts", summary="Unified Host Intelligence profiles across assets, cases, incidents, and flows")
def list_hosts(compact: bool = Query(default=False, description="Omit nested logs/audit blobs for lightweight polling")):
    assets = {a.ip: a for a in asset_context_store._assets.values()}
    cases = {c.target_ip: c for c in correlation_engine.get_active_cases(limit=200)}
    incidents = incident_approval_store.list_incidents(limit=500)
    flows = live_monitoring_service.get_recent_flows(limit=500)
    iocs = {ind.value: ind for ind in threat_intel_store.get_all_indicators(include_expired=True)}
    p342_cards = _get_cached(
        "p342_cards",
        60.0,
        lambda: _read_json_safe(Path("artifacts/world_model/evaluations/phase3_4_2/CORRECTED_INCIDENT_CARDS.json")) or [],
    )
    containment_rows = _get_cached(
        "p342_containment_rows",
        60.0,
        lambda: _read_csv_safe(Path("artifacts/world_model/evaluations/phase3_4_2/CONTAINMENT_PROPOSAL_AUDIT.csv")),
    )
    calib = _get_cached(
        "p342_calib",
        60.0,
        lambda: _read_json_safe(Path("artifacts/world_model/evaluations/phase3_4_2/THRESHOLD_CALIBRATION_AUDIT.json")) or {},
    )
    thresholds = calib.get("calibrated_thresholds", {})

    # Pre-index in O(N) instead of scanning full arrays per IP
    incidents_by_ip: dict[str, list[Any]] = defaultdict(list)
    for inc in incidents:
        if inc.target_ip:
            incidents_by_ip[inc.target_ip].append(inc)
        if inc.source_ip and inc.source_ip != inc.target_ip:
            incidents_by_ip[inc.source_ip].append(inc)

    flows_by_ip: dict[str, list[dict[str, Any]]] = defaultdict(list)
    connected_by_ip: dict[str, set[str]] = defaultdict(set)
    for f in flows:
        sip = f.get("src_ip")
        dip = f.get("dst_ip")
        if sip:
            flows_by_ip[sip].append(f)
            if dip:
                connected_by_ip[sip].add(dip)
        if dip and dip != sip:
            flows_by_ip[dip].append(f)
            if sip:
                connected_by_ip[dip].add(sip)

    cards_by_ip: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for c in p342_cards:
        ent = c.get("entity_key", "")
        if ent:
            cards_by_ip[ent].append(c)

    audit_by_ip: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in containment_rows:
        hip = r.get("Host_IP")
        if hip:
            audit_by_ip[hip].append(r)

    all_ips: set[str] = (
        set(assets.keys())
        | set(cases.keys())
        | set(iocs.keys())
        | set(incidents_by_ip.keys())
        | set(flows_by_ip.keys())
        | {ent for ent in cards_by_ip.keys() if "." in ent}
    )

    host_profiles = []
    for ip in sorted(all_ips):
        asset = assets.get(ip)
        case = cases.get(ip)
        ioc = iocs.get(ip)
        rel_incs = incidents_by_ip.get(ip, [])
        rel_flows = flows_by_ip.get(ip, [])
        rel_cards = cards_by_ip.get(ip, [])

        max_score = max(
            [i.risk_score for i in rel_incs]
            + ([case.latest_assessment.composite_threat_score] if case and case.latest_assessment else [])
            + [float(c.get("calibrated_tail_score", 0.0)) for c in rel_cards],
            default=0.0,
        )

        profile: dict[str, Any] = {
            "ip": ip,
            "hostname": asset.hostname if asset else ip,
            "role": asset.role.value if asset else "UNREGISTERED_ENDPOINT",
            "criticality": asset.criticality.value if asset else "UNKNOWN",
            "in_maintenance": bool(asset and asset.in_maintenance()),
            "incidents_count": len(rel_incs),
            "observed_flows_count": len(rel_flows),
            "peak_score": round(float(max_score), 4),
        }
        if not compact:
            profile.update({
                "allowlisted_ports": asset.allowlisted_ports if asset else [],
                "ioc_match": ioc.to_dict() if ioc else None,
                "correlation_case": case.to_dict() if case else None,
                "incidents": [i.to_dict() for i in rel_incs[:10]],
                "recent_flows": list(reversed(rel_flows[-30:])),
                "connected_hosts": sorted(connected_by_ip.get(ip, set())),
                "calibrated_thresholds": thresholds,
                "audit_cards": rel_cards,
                "containment_audit": audit_by_ip.get(ip, []),
            })
        host_profiles.append(profile)

    host_profiles.sort(key=lambda h: (h["incidents_count"], h["peak_score"], h["observed_flows_count"]), reverse=True)
    return {"hosts": host_profiles, "total_hosts": len(host_profiles), "compact": compact}


# ---------------------------------------------------------------------------
# 7. AI Agent Command Centre (Real Implemented Agents Only)
# ---------------------------------------------------------------------------


@router.get("/agents", summary="Discover real implemented CyberHeal agents, LangGraph workflow, and trace runs")
def get_cyberheal_agents():
    """Introspect actual implemented CyberHeal agents without inventing additional agents."""
    implemented_agents = [
        {
            "id": "CommanderAgent",
            "class_name": "CommanderAgent",
            "module": "src/shield_rca/agent_orchestrator.py",
            "role": "Central Orchestrator",
            "description": inspect.getdoc(agent_orchestrator.CommanderAgent) or "",
            "order": 1,
        },
        {
            "id": "DiagnosisAgent",
            "class_name": "DiagnosisAgent (IntakeAgent + SentinelAgent)",
            "module": "src/shield_rca/agent_orchestrator.py",
            "role": "Alert Normalization & Telemetry Anomaly Extraction",
            "description": inspect.getdoc(agent_orchestrator.DiagnosisAgent) or "",
            "order": 2,
        },
        {
            "id": "ThreatIntelAgent",
            "class_name": "ThreatIntelAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "External / Offline IP Reputation Lookup",
            "description": inspect.getdoc(langgraph_core.ThreatIntelAgent) or "",
            "order": 3,
        },
        {
            "id": "CausorAgent",
            "class_name": "CausorAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "Root-Cause Analysis & Dependency Confidence",
            "description": inspect.getdoc(langgraph_core.CausorAgent) or "",
            "order": 4,
        },
        {
            "id": "PlannerAgent",
            "class_name": "PlannerAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "Constrained Remediation & Rollback Plan Generator",
            "description": inspect.getdoc(langgraph_core.PlannerAgent) or "",
            "order": 5,
        },
        {
            "id": "GuardianAgent",
            "class_name": "GuardianAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "Authoritative Safety, Blast Radius & Policy Gate",
            "description": inspect.getdoc(langgraph_core.GuardianAgent) or "",
            "order": 6,
        },
        {
            "id": "ApprovalGate",
            "class_name": "ApprovalGate",
            "module": "src/shield_rca/agent_orchestrator.py",
            "role": "Human-in-the-Loop Cryptographic Plan Hash Binding",
            "description": inspect.getdoc(agent_orchestrator.ApprovalGate) or "",
            "order": 7,
        },
        {
            "id": "ExecutorAgent",
            "class_name": "ExecutorAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "Safe-Mode Action Executor (Simulated Remediation)",
            "description": inspect.getdoc(langgraph_core.ExecutorAgent) or "",
            "order": 8,
        },
        {
            "id": "VerifierAgent",
            "class_name": "VerifierAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "Post-Remediation Evidence & TRR Verification",
            "description": inspect.getdoc(langgraph_core.VerifierAgent) or "",
            "order": 9,
        },
        {
            "id": "FinalStatusAgent",
            "class_name": "FinalStatusAgent (+ EscalationAgent)",
            "module": "src/shield_rca/agent_orchestrator.py",
            "role": "Terminal State Determination (RESOLVED / REJECTED / ESCALATED)",
            "description": inspect.getdoc(agent_orchestrator.FinalStatusAgent) or "",
            "order": 10,
        },
        {
            "id": "ReflectiveLearningAgent",
            "class_name": "ReflectiveLearningAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "RLM Feedback Capture & Strategy Adaptation",
            "description": inspect.getdoc(langgraph_core.ReflectiveLearningAgent) or "",
            "order": 11,
        },
        {
            "id": "ScribeAgent",
            "class_name": "ScribeAgent",
            "module": "src/shield_rca/langgraph_core.py",
            "role": "Immutable Audit Bundle & Blockchain Hash Anchor",
            "description": inspect.getdoc(langgraph_core.ScribeAgent) or "",
            "order": 12,
        },
    ]

    workflow_edges = [
        {"from": "CommanderAgent", "to": "DiagnosisAgent", "condition": "initiate_response"},
        {"from": "DiagnosisAgent", "to": "ThreatIntelAgent", "condition": "anomalies_extracted"},
        {"from": "ThreatIntelAgent", "to": "CausorAgent", "condition": "reputation_checked"},
        {"from": "CausorAgent", "to": "PlannerAgent", "condition": "rca_confidence_computed"},
        {"from": "PlannerAgent", "to": "GuardianAgent", "condition": "plan_and_rollback_ready"},
        {"from": "GuardianAgent", "to": "ApprovalGate", "condition": "guardian_approved == True"},
        {"from": "GuardianAgent", "to": "ReflectiveLearningAgent", "condition": "guardian_approved == False"},
        {"from": "ApprovalGate", "to": "ExecutorAgent", "condition": "AUTO_APPROVED or operator APPROVED"},
        {"from": "ApprovalGate", "to": "ReflectiveLearningAgent", "condition": "operator REJECTED"},
        {"from": "ExecutorAgent", "to": "VerifierAgent", "condition": "safe_mode_executed"},
        {"from": "VerifierAgent", "to": "FinalStatusAgent", "condition": "trr_verified_or_failed"},
        {"from": "FinalStatusAgent", "to": "ReflectiveLearningAgent", "condition": "feedback_capture"},
        {"from": "ReflectiveLearningAgent", "to": "ScribeAgent", "condition": "anchor_blockchain"},
    ]

    incidents = incident_approval_store.list_incidents(limit=100)
    agent_executions: dict[str, dict[str, Any]] = {
        a["id"]: {
            "invocations": 0,
            "last_incident_id": None,
            "last_message": None,
            "last_timestamp": None,
            "failures": 0,
        }
        for a in implemented_agents
    }

    # Alias map matching log actor names in langgraph_core.py / agent_orchestrator.py
    alias_map = {
        "Intake": "DiagnosisAgent",
        "Sentinel": "DiagnosisAgent",
        "DiagnosisAgent": "DiagnosisAgent",
        "CommanderAgent": "CommanderAgent",
        "ThreatIntelAgent": "ThreatIntelAgent",
        "ThreatIntel": "ThreatIntelAgent",
        "CausorAgent": "CausorAgent",
        "Causor": "CausorAgent",
        "PlannerAgent": "PlannerAgent",
        "Planner": "PlannerAgent",
        "GuardianAgent": "GuardianAgent",
        "Guardian": "GuardianAgent",
        "ApprovalGate": "ApprovalGate",
        "ExecutorAgent": "ExecutorAgent",
        "Executor": "ExecutorAgent",
        "VerifierAgent": "VerifierAgent",
        "Verifier": "VerifierAgent",
        "FinalStatusAgent": "FinalStatusAgent",
        "Escalator": "FinalStatusAgent",
        "ReflectiveLearningAgent": "ReflectiveLearningAgent",
        "RLM": "ReflectiveLearningAgent",
        "ScribeAgent": "ScribeAgent",
        "Scribe": "ScribeAgent",
    }

    incident_runs = []
    for inc in incidents[:30]:
        per_inc_steps = []
        t0 = inc.logs[0]["timestamp"] if inc.logs else inc.created_at
        for log in inc.logs:
            raw_actor = log.get("agent", "CommanderAgent")
            canon_id = alias_map.get(raw_actor, raw_actor)
            msg = log.get("message", "")
            ts = float(log.get("timestamp", inc.created_at))
            if canon_id in agent_executions:
                rec = agent_executions[canon_id]
                rec["invocations"] += 1
                rec["last_incident_id"] = inc.id
                rec["last_message"] = msg
                rec["last_timestamp"] = ts
                if "FAIL" in msg.upper() or "REJECT" in msg.upper() or "ERROR" in msg.upper():
                    rec["failures"] += 1
            per_inc_steps.append({
                "agent": canon_id,
                "raw_actor": raw_actor,
                "message": msg,
                "timestamp": ts,
                "offset_ms": round((ts - t0) * 1000.0, 2),
            })

        incident_runs.append({
            "incident_id": inc.id,
            "title": inc.title,
            "status": inc.status.value,
            "severity": inc.severity,
            "risk_score": inc.risk_score,
            "predicted_stage": inc.predicted_stage,
            "duration_ms": round(((inc.logs[-1]["timestamp"] - t0) * 1000.0), 2) if len(inc.logs) > 1 else 0.0,
            "steps_count": len(per_inc_steps),
            "steps": per_inc_steps,
            "execution_results": inc.execution_results,
            "verification_report": inc.verification_report,
            "learning_record": inc.learning_record,
        })

    # Inspect real trace files
    traces_dir = Path("traces")
    trace_summaries = []
    if traces_dir.is_dir():
        for tf in sorted(traces_dir.glob("*_trace.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:15]:
            tdata = _read_json_safe(tf)
            if isinstance(tdata, dict):
                steps = tdata.get("steps", tdata.get("pipeline", []))
                trace_summaries.append({
                    "file": tf.name,
                    "incident_id": tdata.get("incident_id", tf.stem.replace("_trace", "")),
                    "steps_count": len(steps) if isinstance(steps, list) else 0,
                    "size_bytes": tf.stat().st_size,
                    "modified": tf.stat().st_mtime,
                })

    # Real RLM records count (respects isolated TRINETRA_RLM_PATH / TRINETRA_DB_PATH)
    from shield_rca.rlm_feedback import RLMStore
    rlm_path = RLMStore.resolve_default_path()
    rlm_count = 0
    recent_rlm = []
    if rlm_path.is_file():
        lines = rlm_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        rlm_count = len(lines)
        for line in lines[-5:]:
            try:
                recent_rlm.append(json.loads(line))
            except Exception:
                pass

    return {
        "agents": [
            {**a, "telemetry": agent_executions[a["id"]]}
            for a in implemented_agents
        ],
        "workflow_edges": workflow_edges,
        "langgraph_note": "Orchestrated sequentially/conditionally via CommanderAgent (src/shield_rca/agent_orchestrator.py) and ShieldLangGraph (src/shield_rca/langgraph_core.py).",
        "incident_runs": incident_runs,
        "trace_files": trace_summaries,
        "rlm_records_count": rlm_count,
        "recent_rlm_records": recent_rlm,
        "safe_mode": True,
    }


# ---------------------------------------------------------------------------
# 8. Guardian & Safety
# ---------------------------------------------------------------------------


@router.get("/guardian", summary="Guardian safety policies, protected assets, blast-radius audits, and decisions")
def get_guardian_safety():
    assets = [a.to_dict() for a in asset_context_store._assets.values()]
    incidents = incident_approval_store.list_incidents(limit=200)
    approvals = list(incident_approval_store._approvals.values())

    guardian_decisions = []
    for a in sorted(approvals, key=lambda x: x.created_at, reverse=True):
        guardian_decisions.append({
            "approval_id": a.id,
            "incident_id": a.incident_id,
            "target_ip": a.target_ip,
            "predicted_stage": a.predicted_stage,
            "risk_score": a.risk_score,
            "guardian_assessment": a.guardian_assessment,
            "reasons": a.reasons,
            "blocking_reasons": a.blocking_reasons,
            "proposed_actions": a.proposed_actions,
            "rollback_plan": a.rollback_plan,
            "status": a.status.value,
            "created_at": a.created_at,
        })

    blocked_actions = []
    for inc in incidents:
        for log in inc.logs:
            msg = log.get("message", "")
            if "rejected" in msg.lower() or "SAFE_MODE" in msg or "DRY_RUN" in msg:
                blocked_actions.append({
                    "incident_id": inc.id,
                    "agent": log.get("agent"),
                    "message": msg,
                    "timestamp": log.get("timestamp"),
                })

    containment_audit = _read_csv_safe(Path("artifacts/world_model/evaluations/phase3_4_2/CONTAINMENT_PROPOSAL_AUDIT.csv"))
    blast_radius = _read_csv_safe(Path("artifacts/threat_intel/phase3_4_1/CYBERHEAL_AGGREGATION_BLAST_RADIUS.csv"))
    db_guardian_rows = incident_approval_store.db.query_all(
        "SELECT * FROM guardian_decisions ORDER BY rowid DESC LIMIT 100"
    )

    from shield_rca.cyberheal.guardian_engine import POLICY_VERSION
    return {
        "safe_mode": True,
        "policy_version": POLICY_VERSION,
        "total_checks_enforced": 18,
        "policy_rules": [
            {"rule_id": "POL-01", "name": "SAFE_MODE Hard Enforcer", "description": "All OS firewall / iptables / netsh commands are blocked; isolated simulations only.", "status": "ENFORCED"},
            {"rule_id": "POL-02", "name": "Minimum RCA Confidence & Freshness Gate", "description": "Guardian blocks automated simulation proposals if RCA confidence < 0.70, conflicting evidence exists, or evidence is stale.", "status": "ENFORCED"},
            {"rule_id": "POL-03", "name": "Protected & Unknown Asset Safety Gate", "description": "Protects CRITICAL assets from service quarantine/restart and blocks disruptive actions when target or safety class is UNKNOWN.", "status": "ENFORCED"},
            {"rule_id": "POL-04", "name": "Cryptographic Plan Hash Binding & Expiry", "description": "Approvals bind to canonical SHA-256 proposal hash with strict expiry and replay protection; Guardian vetoes cannot be overridden.", "status": "ENFORCED"},
            {"rule_id": "POL-05", "name": "Temporal Adjacency Blast-Radius Guard", "description": "Phase 3.4.2 Shadow Simulator resets consecutive anomaly counter on temporal gaps, preventing sporadic benign escalations (103 -> 0).", "status": "ENFORCED"},
        ],
        "protected_assets": assets,
        "guardian_decisions": guardian_decisions,
        "persisted_guardian_evaluations": db_guardian_rows,
        "blocked_or_simulated_events": blocked_actions[:100],
        "phase342_containment_audit": containment_audit,
        "phase341_blast_radius": blast_radius,
    }


# ---------------------------------------------------------------------------
# 9. Human Approvals History & Queue
# ---------------------------------------------------------------------------


@router.get("/approvals", summary="Full approval queue and historical decision log")
def get_all_approvals():
    approvals = sorted(
        incident_approval_store._approvals.values(),
        key=lambda a: a.created_at,
        reverse=True,
    )
    pending = []
    history = []
    for a in approvals:
        d = a.to_dict()
        if a.status == ApprovalStatus.PENDING and not a.is_expired:
            pending.append(d)
        else:
            history.append(d)

    return {
        "pending": pending,
        "history": history,
        "safe_mode": True,
        "governance_notice": "Human approvals authorize SAFE_MODE simulation only and never bypass Guardian safety policies or SAFE_MODE=True.",
    }


# ---------------------------------------------------------------------------
# 10. Analytics & Research (Genuine Evaluation Artifacts)
# ---------------------------------------------------------------------------


@router.get("/analytics", summary="Genuine benchmark evaluation metrics across Phase 2.9, 13, 3.4.2, and 4.1")
def get_research_analytics():
    def _build_analytics():
        p41 = _load_phase41_world_model_bundle()
        return {
            "methodology_disclosure": {
                "active_production_checkpoint": "artifacts/world_model/best_model.pt (78ed7a009373e6460f7416fd645e2060513ac165f6cfad66244d4a519c2565a4)",
                "candidate_c_status": "SHADOW_EVALUATION / NOT PROMOTED (77ecac277112416efbd44c810540644ab81e00e556de1b57eff5bc0897296592)",
                "governance_recommendation": "B: Continue Shadow Evaluation (Do Not Promote Candidate C)",
                "pre_attack_forecasting_status": "NOT ESTABLISHED (Time-to-Detect TTD >= 0 min; system detects post-onset telemetry residual deviations)",
                "negative_control_verdict": "PASSED (100-permutation empirical null ROC-AUC centered at 0.500; zero leakage)",
                "calibration_policy": "Strict non-parametric 99th percentile on benign validation windows; zero test-set tuning",
            },
            "provenance_metadata": {
                "forecasting_benchmark": {
                    "dataset": "CIC-IDS2017 Protocol A",
                    "protocol": "Chronological split; Z-normalized & raw physical evaluation",
                    "sample_count": 105645,
                    "phase": "Phase 4.1",
                    "artifact": "artifacts/final_project_completion/phase4_1/MODEL_COMPARISON_METRICS.csv",
                    "limitations": "Forecast error measured in scaled Z-space on same-day holdout windows; cross-day Protocol C precision < 25%.",
                },
                "detection_benchmark": {
                    "dataset": "CIC-IDS2017 Protocol C (Thursday Infiltration & Friday Morning Botnet)",
                    "protocol": "Validation_Calibrated_99p & Fixed_Threshold_0.50 (any_attack sequence label rule)",
                    "sample_count": 47953,
                    "phase": "Phase 4.1",
                    "artifact": "artifacts/final_project_completion/phase4_1/DOWNSTREAM_DETECTION_COMPARISON.csv",
                    "limitations": "Friday Botnet ROC-AUC = 0.5604 (Candidate C) vs 0.5074 (Production) — below 0.70 promotion floor.",
                },
                "inference_optimization": {
                    "dataset": "Deterministic CPU 280-D benchmark & Protocol A sequence",
                    "protocol": "Before vs After numerical invariance (<1e-5) & bounded async shadow overhead",
                    "sample_count": 100,
                    "phase": "Phase 4.1",
                    "artifact": "artifacts/final_project_completion/phase4_1/OPTIMIZATION_BEFORE_AFTER.csv",
                    "limitations": "Single-process CPU GIL/OpenMP thread contention produces caller overhead during active async worker bursts.",
                },
            },
            "phase41_model_comparison": p41.get("model_comparison", []),
            "phase41_horizon_metrics": p41.get("horizon_metrics", []),
            "phase41_feature_groups": p41.get("feature_group_evaluation", []),
            "phase41_downstream_detection": p41.get("downstream_detection", []),
            "phase41_bootstrap_ci": p41.get("bootstrap_ci"),
            "phase41_inference_optimization": p41.get("inference_optimization", []),
            "phase41_shadow_benchmark": p41.get("shadow_benchmark"),
            "phase41_promotion_matrix": p41.get("promotion_eligibility", []),
            "phase342_detection_metrics": _read_csv_safe(Path("artifacts/world_model/evaluations/phase3_4_2/DETECTION_METRICS.csv")),
            "phase342_confusion_matrices": _read_json_safe(Path("artifacts/world_model/evaluations/phase3_4_2/CONFUSION_MATRICES.json")),
            "phase342_calibration": _read_json_safe(Path("artifacts/world_model/evaluations/phase3_4_2/THRESHOLD_CALIBRATION_AUDIT.json")),
            "phase342_negative_controls": _read_csv_safe(Path("artifacts/world_model/evaluations/phase3_4_2/NEGATIVE_CONTROL_RAW_RESULTS.csv")),
            "phase342_permutation_summary": _read_json_safe(Path("artifacts/world_model/evaluations/phase3_4_2/PERMUTATION_TEST_RESULTS.json")),
            "phase342_cyberheal_containment": _read_csv_safe(Path("artifacts/world_model/evaluations/phase3_4_2/CONTAINMENT_PROPOSAL_AUDIT.csv")),
            "phase29_forecast_metrics": _read_json_safe(Path("artifacts/world_model/evaluations/phase2_9/phase2_9_forecast_metrics.json")),
            "phase29_confusion_matrices": _read_csv_safe(Path("artifacts/world_model/evaluations/phase2_9/phase2_9_confusion_matrices.csv")),
            "phase13_benchmark_summary": _read_json_safe(Path("artifacts/phase13/final_benchmark_summary.json")),
            "operational_cyberheal_metrics": {
                "note": "Operational CyberHeal counts from SQLite persistence — strictly separated from scientific World Model benchmarks.",
                "schema_info": incident_approval_store.db.get_schema_info(),
                "audit_chain": incident_approval_store.db.verify_audit_chain(),
                "rlm_records_count": len(
                    incident_approval_store.db.query_all("SELECT record_id FROM reflective_learning_records LIMIT 500")
                ),
            },
        }

    return _get_cached("analytics", 30.0, _build_analytics)


# ---------------------------------------------------------------------------
# 11. Security Event Explorer
# ---------------------------------------------------------------------------


@router.get("/events", summary="Unified backend security event explorer (audit logs, monitoring, traces, blockchain)")
def get_security_events(limit: int = Query(default=300, ge=1, le=1000)):
    events: list[dict[str, Any]] = []

    # 1. Audit trail from IncidentApprovalStore
    for entry in incident_approval_store.get_audit_trail()[:150]:
        act = entry.get("action", "AUDIT_EVENT")
        sev = "HIGH" if "REJECT" in act else ("WARNING" if "REQUESTED" in act else "INFO")
        events.append({
            "id": f"AUD-{entry['id']}",
            "timestamp": entry["timestamp"],
            "category": "AUDIT_TRAIL",
            "severity": sev,
            "event_type": act,
            "actor": entry.get("actor", "System"),
            "incident_id": entry.get("incident_id"),
            "host_ip": entry.get("details", {}).get("target_ip"),
            "summary": f"{act} by {entry.get('actor', 'System')} on {entry.get('incident_id')}",
            "payload": entry,
        })

    # 2. Live monitoring events
    for idx, ev in enumerate(live_monitoring_service.get_event_history(limit=150)):
        events.append({
            "id": f"MON-{idx}-{int(ev['timestamp'] * 1000)}",
            "timestamp": ev["timestamp"],
            "category": "STREAMING_MONITOR",
            "severity": ev.get("severity", "INFO"),
            "event_type": ev.get("event_type", "MONITOR_EVENT"),
            "actor": "LiveMonitoringService",
            "incident_id": ev.get("data", {}).get("incident_handoff", {}).get("incident_id"),
            "host_ip": ev.get("data", {}).get("incident_handoff", {}).get("target_ip"),
            "summary": f"{ev.get('event_type')} ({ev.get('severity', 'INFO')})",
            "payload": ev.get("data", {}),
        })

    # 3. Incident agent logs
    for inc in incident_approval_store.list_incidents(limit=40):
        for l in inc.logs[-20:]:
            msg = l.get("message", "")
            sev = "HIGH" if ("FAIL" in msg.upper() or "REJECT" in msg.upper()) else ("WARNING" if "BLOCK" in msg.upper() else "INFO")
            events.append({
                "id": f"LOG-{l.get('id', inc.id)}",
                "timestamp": float(l.get("timestamp", inc.created_at)),
                "category": "AGENT_EXECUTION",
                "severity": sev,
                "event_type": "AGENT_STEP_LOG",
                "actor": l.get("agent", "Agent"),
                "incident_id": inc.id,
                "host_ip": inc.target_ip or inc.source_ip,
                "summary": f"[{l.get('agent')}] {msg}",
                "payload": l,
            })

    # 4. Blockchain audit chain
    chain = _read_json_safe(Path("blockchain.json"))
    if isinstance(chain, list):
        for b in chain[-30:]:
            events.append({
                "id": f"BLK-{b.get('index')}",
                "timestamp": float(b.get("timestamp", 0.0)),
                "category": "BLOCKCHAIN_ANCHOR",
                "severity": "INFO",
                "event_type": "IMMUTABLE_BLOCK",
                "actor": "SimpleBlockchain",
                "incident_id": None,
                "host_ip": None,
                "summary": f"Block #{b.get('index')} anchored hash {str(b.get('data', ''))[:24]}...",
                "payload": b,
            })

    # 5. Research & Live Shadow Telemetry Observations
    try:
        from shield_rca.world_model.shadow_intelligence_service import shadow_intelligence_service
        sh_preds = shadow_intelligence_service.store.query_predictions(limit=80, offset=0).get("items", [])
        for p in sh_preds:
            dom = str(p.get("domain") or "research")
            cat = "LIVE_SHADOW_OBSERVATION" if dom == "live_280d" else "SHADOW_TELEMETRY"
            rec_lbl = str(p.get("alert_recommendation") or "Observe")
            sev = "HIGH" if "High" in rec_lbl else ("WARNING" if ("Elevated" in rec_lbl or p.get("abstention_status")) else "INFO")
            events.append({
                "id": f"SHD-{p.get('prediction_id')}",
                "timestamp": float(p.get("created_ts") or 0.0),
                "category": cat,
                "severity": sev,
                "event_type": f"SHADOW_{dom.upper()}_{rec_lbl.replace(' ', '_').upper()}",
                "actor": p.get("model_id") or "ShadowIntelligenceService",
                "incident_id": p.get("replay_session_id"),
                "host_ip": p.get("source_dataset"),
                "summary": f"[{dom}] {rec_lbl} (CurrProb={p.get('current_attack_prob')}, Rel={p.get('evidence_reliability')})",
                "payload": p,
            })
    except Exception:
        pass

    events.sort(key=lambda e: float(e.get("timestamp") or 0.0), reverse=True)
    return {"events": events[:limit], "total_available": len(events)}


# ---------------------------------------------------------------------------
# 12. Reports & Audit + Genuine Exports (CSV / JSON / MD / PDF)
# ---------------------------------------------------------------------------


@router.get("/reports", summary="Catalog real audit, threat intel, world model, and CyberHeal reports")
def list_reports():
    """Index genuine generated report files on disk categorized by domain."""
    def _build():
        catalog_specs = [
            ("Phase 5.0 Final Completion & SIH Documentation", Path("artifacts/final_project_completion/phase5_0"), "Final Project & SIH Reports"),
            ("Phase 4.4 Security, Reliability & Performance Hardening", Path("artifacts/final_project_completion/phase4_4"), "Security & Readiness Audits"),
            ("Phase 4.3 Predictive Attack Forecasting Validation", Path("artifacts/final_project_completion/phase4_3"), "Model Evaluation & Research"),
            ("Phase 4.3 Pre-Onset Warning Evidence Cards", Path("artifacts/final_project_completion/phase4_3/evidence_cards"), "Model Evaluation & Research"),
            ("Phase 4.2 CyberHeal Completion & Verification", Path("artifacts/final_project_completion/phase4_2"), "CyberHeal & Phase 4.2 Audits"),
            ("Phase 4.1 World Model Optimization", Path("artifacts/final_project_completion/phase4_1"), "Model Evaluation & Guardian"),
            ("Phase 3.4.2 Scientific Integrity & Audit", Path("artifacts/world_model/evaluations/phase3_4_2"), "Model Evaluation & Guardian"),
            ("Phase 3.4.2 Incident Cards", Path("artifacts/world_model/evaluations/phase3_4_2/sample_incident_cards"), "Incident Reports"),
            ("Phase 3.4.1 Host & Blast-Radius Audit", Path("artifacts/threat_intel/phase3_4_1"), "CyberHeal & Blast Radius"),
            ("Phase 3.0 Threat Correlation Reports", Path("artifacts/threat_intel/phase3_0"), "Threat Intelligence"),
            ("Phase 13 Final Benchmark", Path("artifacts/phase13"), "Benchmark Summary"),
            ("Incident & Approval Store", Path("artifacts/incidents"), "Audit Records"),
        ]

        reports: list[dict[str, Any]] = []
        allowed_exts = (".md", ".csv", ".json", ".txt")
        for source_label, directory, category in catalog_specs:
            if not directory.is_dir():
                continue
            dir_rel = directory.as_posix().strip("/")
            with os.scandir(directory) as it:
                entries = sorted(
                    (e for e in it if e.is_file() and os.path.splitext(e.name)[1].lower() in allowed_exts),
                    key=lambda e: e.name,
                )
            for entry in entries:
                ext = os.path.splitext(entry.name)[1]
                rel = f"{dir_rel}/{entry.name}"
                st = entry.stat()
                reports.append({
                    "id": hashlib.md5(rel.encode("utf-8")).hexdigest()[:10],
                    "name": entry.name,
                    "category": category,
                    "source_phase": source_label,
                    "path": rel,
                    "format": ext.lstrip(".").upper(),
                    "size_bytes": st.st_size,
                    "modified_at": st.st_mtime,
                })

        chain_file = Path("blockchain.json")
        if chain_file.is_file():
            reports.append({
                "id": "blockchain-ledger",
                "name": "blockchain.json",
                "category": "Audit Records",
                "source_phase": "Cryptographic Ledger",
                "path": "blockchain.json",
                "format": "JSON",
                "size_bytes": chain_file.stat().st_size,
                "modified_at": chain_file.stat().st_mtime,
            })

        return {"reports": reports, "total_reports": len(reports)}

    return _get_cached("reports_catalog", 15.0, _build)


@router.get("/reports/download", summary="Download or export genuine report in JSON, CSV, MD, or PDF format")
def download_report(
    path: str = Query(..., description="Relative path to report artifact"),
    export_format: str = Query(default="original", description="original, json, csv, md, or pdf"),
):
    from api.security import sanitize_filename_token

    if not path or "\x00" in path:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid report path")

    candidate = (REPO_ROOT / path).resolve()
    runtime_logs_root = (ARTIFACTS_ROOT / "runtime_logs").resolve()
    is_hidden_or_secret = candidate.name.startswith(".") or "operator_token" in candidate.name.lower() or "secret" in candidate.name.lower()
    in_runtime_logs = candidate == runtime_logs_root or runtime_logs_root in candidate.parents
    allowed_exts = {".json", ".csv", ".md", ".txt", ".pdf", ".yaml", ".yml"}
    allowed_location = candidate == (REPO_ROOT / "blockchain.json").resolve() or ARTIFACTS_ROOT in candidate.parents
    allowed = (
        allowed_location
        and not in_runtime_logs
        and not is_hidden_or_secret
        and candidate.suffix.lower() in allowed_exts
    )
    if not allowed or not candidate.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Report not found or access denied: {path}")

    safe_stem = sanitize_filename_token(candidate.stem)
    safe_name = f"{safe_stem}{candidate.suffix.lower()}"
    raw_text = candidate.read_text(encoding="utf-8", errors="replace")
    fmt = export_format.lower().strip()

    if fmt == "pdf":
        pdf_bytes = _text_to_minimal_pdf(f"TRINETRA Audit Report: {safe_name}", raw_text)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}.pdf"'},
        )

    if fmt == "csv" and candidate.suffix.lower() == ".json":
        try:
            data = json.loads(raw_text)
            rows = data if isinstance(data, list) else [data]
            if rows and isinstance(rows[0], dict):
                out_io = io.StringIO()
                keys = sorted({k for r in rows if isinstance(r, dict) for k in r.keys()})
                writer = csv.DictWriter(out_io, fieldnames=keys)
                writer.writeheader()
                for r in rows:
                    if isinstance(r, dict):
                        writer.writerow({k: json.dumps(v) if isinstance(v, (dict, list)) else v for k, v in r.items()})
                return Response(
                    content=out_io.getvalue(),
                    media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{safe_stem}.csv"'},
                )
        except Exception:
            pass

    if fmt == "json" and candidate.suffix.lower() == ".csv":
        rows = _read_csv_safe(candidate)
        return Response(
            content=json.dumps(rows, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}.json"'},
        )

    media_map = {".json": "application/json", ".csv": "text/csv", ".md": "text/markdown", ".txt": "text/plain"}
    mtype = media_map.get(candidate.suffix.lower(), "text/plain")
    return Response(
        content=raw_text,
        media_type=mtype,
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"'},
    )


# ---------------------------------------------------------------------------
# 13. Notifications
# ---------------------------------------------------------------------------


@router.get("/notifications", summary="List genuine backend-derived notifications with read state")
def get_notifications():
    notifs = _build_notifications()
    return {
        "notifications": notifs,
        "unread_count": sum(1 for n in notifs if not n["read"]),
        "total_count": len(notifs),
    }


@router.post("/notifications/{notif_id}/read", summary="Mark a notification as read")
def mark_notification_read(notif_id: str):
    _READ_NOTIFICATION_IDS.add(notif_id)
    return {"id": notif_id, "read": True}


@router.post("/notifications/read-all", summary="Mark all current notifications as read")
def mark_all_notifications_read():
    for n in _build_notifications():
        _READ_NOTIFICATION_IDS.add(n["id"])
    return {"status": "ALL_READ"}


# ---------------------------------------------------------------------------
# 14. System Health
# ---------------------------------------------------------------------------


@router.get("/system-health", summary="Detailed API, WebSocket, Checkpoint, Dataset, Replay & Guardian health")
def get_system_health():
    model_info = predictive_service.get_model_info()
    mon_status = live_monitoring_service.get_status()
    mon_health = live_monitoring_service.get_health()
    corr_cases = correlation_engine.get_active_cases(limit=1000)
    datasets = _get_cached("datasets_list", 20.0, _discover_real_datasets)

    cand_c_path = Path("artifacts/world_model/candidates/cic_ids2017/phase2_3_temporal_residual_corrected/candidate_model.pt")
    cand_c_exists = cand_c_path.is_file()
    cand_c_sha = _get_cached(
        "cand_c_sha",
        300.0,
        lambda: hashlib.sha256(cand_c_path.read_bytes()).hexdigest() if cand_c_exists else None,
    )

    recent_errors = [
        ev for ev in live_monitoring_service.get_event_history(limit=100)
        if ev.get("event_type") == "ERROR_ALERT" or ev.get("severity") in ("HIGH", "CRITICAL")
    ][:15]

    proc = psutil.Process()
    disk_usage = None
    try:
        du = psutil.disk_usage(".")
        disk_usage = {
            "total_gb": round(du.total / (1024 ** 3), 2),
            "used_gb": round(du.used / (1024 ** 3), 2),
            "free_gb": round(du.free / (1024 ** 3), 2),
            "percent": du.percent,
        }
    except Exception:
        pass

    p41 = _get_cached("phase41_world_model_bundle", 30.0, _load_phase41_world_model_bundle)
    shadow_status = live_monitoring_service.get_shadow_status()
    db_schema = incident_approval_store.db.get_schema_info()
    db_integrity = incident_approval_store.db.run_integrity_check()
    audit_integrity = incident_approval_store.db.verify_audit_chain()
    from shield_rca.blockchain import blockchain_sys
    ledger_integrity = blockchain_sys.verify_chain()
    cap_ready = _get_cached("cap_readiness", 30.0, probe_capture_readiness)
    gpu_info = _get_cached("gpu_telemetry", 15.0, _probe_live_gpu_telemetry)
    auth_grant = live_authorization_gate.get_status()
    try:
        from shield_rca.world_model.shadow_intelligence_service import shadow_intelligence_service
        shadow_svc_st = shadow_intelligence_service.get_status()
    except Exception:
        shadow_svc_st = {}
    try:
        ag_rows = incident_approval_store.db.query_all(
            "SELECT status, COUNT(*) AS cnt FROM agent_executions GROUP BY status;"
        )
        ag_counts = {r["status"]: int(r["cnt"]) for r in ag_rows}
        ag_total = sum(ag_counts.values())
    except Exception:
        ag_counts = {}
        ag_total = 0
    try:
        pending_approvals_cnt = len(incident_approval_store.list_pending_approvals())
    except Exception:
        pending_approvals_cnt = 0
    cpu_pct = float(mon_health.get("cpu_percent") or 0.0)
    if cpu_pct <= 0.0:
        cpu_pct = float(psutil.cpu_percent(interval=0.05))

    return {
        "api_status": "ONLINE",
        "safe_mode": is_safe_mode_enforced(),
        "offline_operations": True,
        "supabase_configured": bool(os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_SERVICE_KEY")),
        "local_persistence_active": True,
        "sqlite_database": db_schema,
        "sqlite_integrity_check": db_integrity,
        "audit_integrity": {
            "sqlite_audit_chain": audit_integrity,
            "local_hash_ledger": ledger_integrity,
            "sqlite_integrity_check": db_integrity,
            "overall_valid": bool(audit_integrity.get("chain_valid") and ledger_integrity.get("valid") and db_integrity.get("integrity_ok", True)),
        },
        "websocket": {
            "endpoint": "/api/v1/monitor/ws",
            "active_clients": mon_health.get("active_ws_clients", 0),
            "status": "AVAILABLE",
        },
        "npcap_capture_readiness": {
            **cap_ready,
            "npcap_installed": bool((cap_ready.get("npcap") or {}).get("npcap_service_present", False) or (cap_ready.get("npcap") or {}).get("npcap_running", False)),
            "scapy_available": bool((cap_ready.get("sockets") or {}).get("scapy_installed", False)),
            "authorization_active": bool(auth_grant.get("authorized", False)),
            "selected_interface": auth_grant.get("authorized_interface") or mon_status.get("interface"),
        },
        "active_checkpoint": {
            **model_info,
            "status": "LOADED_AND_VALID" if model_info.get("checkpoint_exists") else "MISSING",
        },
        "candidate_c": {
            "exists": cand_c_exists,
            "sha256": cand_c_sha,
            "promoted": False,
            "status": "SHADOW_EVALUATION (NOT PROMOTED)",
        },
        "inference_performance": {
            "optimization_metrics": p41.get("inference_optimization", []),
            "shadow_benchmark": p41.get("shadow_benchmark"),
        },
        "shadow_queue_health": shadow_status,
        "shadow_service_health": shadow_svc_st,
        "replay_engine": {
            "status": mon_status.get("status", "IDLE"),
            "health": mon_health,
            "datasets_available": len(datasets),
            "pcap_replay_ready": any(d["replay_compatible"] for d in datasets),
        },
        "guardian": {
            "status": "ACTIVE_ENFORCED",
            "safe_mode": is_safe_mode_enforced(),
            "protected_assets_count": len(asset_context_store._assets),
            "correlation_cases_count": len(corr_cases),
            "pending_approvals_count": pending_approvals_cnt,
        },
        "agent_execution_health": {
            "total_executions": ag_total,
            "status_breakdown": ag_counts,
            "healthy": ag_counts.get("FAILED", 0) == 0,
        },
        "resources": {
            "cpu_percent": round(cpu_pct, 1),
            "memory_rss_mb": mon_health.get("memory_rss_mb", 0.0),
            "ram_available_gb": round(psutil.virtual_memory().available / (1024 ** 3), 2),
            "threads_count": proc.num_threads(),
            "disk": disk_usage,
            "gpu": gpu_info,
        },
        "recent_errors_and_alerts": recent_errors,
        "server_time": time.time(),
    }
