"""Bounded streaming flow/DNS ingestion, normalization, windows, devices & topology (Phase 9.5).

Enforces memory-safe bounded line reads on multi-GB gzip archives (`LANL flows.txt.gz`,
`LANL dns.txt.gz`) and `CTU-13` `.binetflow`. Never inspects payloads, never executes
active scans or probes, and pseudonymizes all host/IP identifiers.
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import math
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shield_rca.v3.network_intelligence.models import (
    AGGREGATION_WINDOWS_S,
    DeviceClassification,
    NetworkFlowRecord,
)
from shield_rca.v3.network_intelligence.privacy import pseudonymize

PROTO_NAMES = {
    "1": "ICMP",
    "6": "TCP",
    "17": "UDP",
    "41": "IPV6",
    "47": "GRE",
    "58": "ICMPV6",
    "tcp": "TCP",
    "udp": "UDP",
    "icmp": "ICMP",
    "igmp": "IGMP",
}

PORT_SERVICES = {
    20: "FTP", 21: "FTP", 22: "SSH", 23: "TELNET", 25: "SMTP", 53: "DNS",
    67: "DHCP", 68: "DHCP", 80: "HTTP", 88: "KERBEROS", 123: "NTP",
    135: "RPC", 137: "NETBIOS", 138: "NETBIOS", 139: "SMB", 389: "LDAP",
    443: "HTTPS", 445: "SMB", 464: "KERBEROS", 636: "LDAPS", 1433: "MSSQL",
    1883: "MQTT", 3306: "MYSQL", 3389: "RDP", 5432: "POSTGRES", 8080: "HTTP_ALT",
    8443: "HTTPS_ALT",
}


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _safe_int(val: Any) -> int | None:
    try:
        s = str(val).strip()
        if not s or s.upper() in {"N/A", "NAN", "NONE", "NULL"}:
            return None
        return int(float(s))
    except (TypeError, ValueError):
        return None


def _safe_float(val: Any) -> float | None:
    try:
        s = str(val).strip()
        if not s or s.upper() in {"N/A", "NAN", "NONE", "NULL"}:
            return None
        f = float(s)
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def _safe_port(val: Any) -> int | None:
    s = str(val or "").strip()
    if not s:
        return None
    if s.startswith("N"):  # LANL ephemeral/named ports like N1234
        return None
    if s.startswith("0x"):
        try:
            return int(s, 16)
        except ValueError:
            return None
    p = _safe_int(s)
    return p if p is not None and 0 <= p <= 65535 else None


def _proto_label(raw: Any) -> str:
    s = str(raw or "").strip().lower()
    return PROTO_NAMES.get(s, s.upper() if s and s.isalnum() else "UNKNOWN")


def _service_from_port(port: int | None, proto: str) -> str:
    if port is not None and port in PORT_SERVICES:
        return PORT_SERVICES[port]
    if proto in {"ICMP", "ICMPV6", "IGMP"}:
        return proto
    return "OTHER" if port is not None else "UNKNOWN"


def _flow_obs_id(source_id: str, ts: float | None, src: str, dst: str, proto: str, dport: int | None, b: int | None, p: int | None) -> str:
    raw = f"{source_id}|{ts}|{src}|{dst}|{proto}|{dport}|{b}|{p}"
    return "obs_" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def stream_lanl_flows(dataset_root: Path, *, max_lines: int = 500, authorization_id: str = "") -> dict[str, Any]:
    """Bounded stream of LANL unified flows (`time,duration,src,sport,dst,dport,proto,pkts,bytes`)."""
    t0 = time.perf_counter()
    path = dataset_root / "02_identity_security/lanl/network_flows/flows.txt.gz"
    if not path.exists():
        return {"status": "MISSING", "source_id": "lanl_flows", "records": [], "stats": {"lines_read": 0}}

    ing_iso = _now_iso()
    seen: set[str] = set()
    records: list[NetworkFlowRecord] = []
    dups = 0
    ooo = 0
    malformed = 0
    prev_ts: float | None = None
    max_lines = max(1, min(int(max_lines), 5000))

    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh):
            if idx >= max_lines:
                break
            parts = line.strip().split(",")
            if len(parts) < 9:
                malformed += 1
                continue
            ts = _safe_float(parts[0])
            dur = _safe_float(parts[1])
            src_id = pseudonymize(parts[2], "host", namespace="lanl_flows")
            sport = _safe_port(parts[3])
            dst_id = pseudonymize(parts[4], "host", namespace="lanl_flows")
            dport = _safe_port(parts[5])
            proto = _proto_label(parts[6])
            pkts = _safe_int(parts[7])
            nbytes = _safe_int(parts[8])

            obs_id = _flow_obs_id("lanl_flows", ts, src_id, dst_id, proto, dport, nbytes, pkts)
            if obs_id in seen:
                dups += 1
                continue
            seen.add(obs_id)

            qflags: list[str] = ["RELATIVE_TIMESTAMP"]
            if ts is not None and prev_ts is not None and ts < prev_ts:
                ooo += 1
                qflags.append("OUT_OF_ORDER")
            if ts is not None:
                prev_ts = ts if prev_ts is None else max(prev_ts, ts)

            missing: list[str] = []
            if sport is None:
                missing.append("src_port")
            if dport is None:
                missing.append("dst_port")
            if dur is None:
                missing.append("duration_s")
            missing.extend(["bytes_in", "bytes_out", "connection_state"])

            fid = "fl_" + hashlib.sha256(f"{src_id}|{dst_id}|{proto}|{dport}".encode("utf-8")).hexdigest()[:12]
            records.append(NetworkFlowRecord(
                observation_id=obs_id,
                flow_id=fid,
                source_id="lanl_flows",
                dataset_version="lanl-unified-v1",
                event_timestamp=ts,
                event_timestamp_iso=None,  # relative seconds only — do NOT fabricate wallclock!
                ingestion_timestamp=ing_iso,
                src_id=src_id,
                dst_id=dst_id,
                protocol=proto,
                service_category=_service_from_port(dport, proto),
                direction="LATERAL_OR_INTERNAL",
                duration_s=dur,
                packets=pkts,
                bytes_total=nbytes,
                src_port=sport,
                dst_port=dport,
                connection_state="UNKNOWN",
                missing_fields=missing,
                quality_flags=qflags,
                authorization_id=authorization_id,
            ))

    return {
        "status": "OK",
        "source_id": "lanl_flows",
        "records": records,
        "stats": {
            "lines_read": min(max_lines, len(records) + dups + malformed),
            "flows_normalized": len(records),
            "duplicates_ignored": dups,
            "out_of_order_count": ooo,
            "malformed_skipped": malformed,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        },
    }


def stream_ctu13_scenario1(dataset_root: Path, *, max_lines: int = 500, authorization_id: str = "") -> dict[str, Any]:
    """Bounded stream of CTU-13 Scenario 1 `.binetflow` (Neris botnet capture)."""
    t0 = time.perf_counter()
    path = dataset_root / "01_network_security/ctu13/CTU-13-Dataset/1/capture20110810.binetflow"
    if not path.exists():
        return {"status": "MISSING", "source_id": "ctu13_scenario1", "records": [], "stats": {"lines_read": 0}}

    ing_iso = _now_iso()
    seen: set[str] = set()
    records: list[NetworkFlowRecord] = []
    label_counts: Counter[str] = Counter()
    dups = 0
    ooo = 0
    malformed = 0
    prev_ts: float | None = None
    max_lines = max(1, min(int(max_lines), 5000))

    with path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        for idx, row in enumerate(reader):
            if idx >= max_lines:
                break
            st_raw = (row.get("StartTime") or "").strip()
            ts: float | None = None
            ts_iso: str | None = None
            if st_raw:
                try:
                    dt = datetime.strptime(st_raw[:19], "%Y/%m/%d %H:%M:%S").replace(tzinfo=timezone.utc)
                    ts = dt.timestamp()
                    ts_iso = dt.strftime("%Y-%m-%dT%H:%M:%SZ")
                except ValueError:
                    malformed += 1
                    continue
            dur = _safe_float(row.get("Dur"))
            proto = _proto_label(row.get("Proto"))
            src_id = pseudonymize(row.get("SrcAddr") or "unknown", "ip", namespace="ctu13_scenario1")
            dst_id = pseudonymize(row.get("DstAddr") or "unknown", "ip", namespace="ctu13_scenario1")
            sport = _safe_port(row.get("Sport"))
            dport = _safe_port(row.get("Dport"))
            state = (row.get("State") or "UNKNOWN").strip().upper()[:24]
            pkts = _safe_int(row.get("TotPkts"))
            tot_bytes = _safe_int(row.get("TotBytes"))
            src_bytes = _safe_int(row.get("SrcBytes"))
            dst_bytes = (tot_bytes - src_bytes) if (tot_bytes is not None and src_bytes is not None and tot_bytes >= src_bytes) else None
            raw_dir = (row.get("Dir") or "").strip()
            direction = "OUTBOUND" if "->" in raw_dir else ("BIDIRECTIONAL" if "<->" in raw_dir else "UNKNOWN")
            lbl = (row.get("Label") or "UNLABELED").strip()
            if "Botnet" in lbl:
                label_counts["BOTNET"] += 1
            elif "Normal" in lbl:
                label_counts["NORMAL"] += 1
            else:
                label_counts["BACKGROUND"] += 1

            obs_id = _flow_obs_id("ctu13_scenario1", ts, src_id, dst_id, proto, dport, tot_bytes, pkts)
            if obs_id in seen:
                dups += 1
                continue
            seen.add(obs_id)

            qflags: list[str] = ["PARTIAL_DATASET_SCENARIO_1"]
            if ts is not None and prev_ts is not None and ts < prev_ts:
                ooo += 1
                qflags.append("OUT_OF_ORDER")
            if ts is not None:
                prev_ts = ts if prev_ts is None else max(prev_ts, ts)

            missing = [k for k, v in [("src_port", sport), ("dst_port", dport), ("duration_s", dur), ("bytes_in", dst_bytes)] if v is None]
            fid = "fl_" + hashlib.sha256(f"{src_id}|{dst_id}|{proto}|{dport}".encode("utf-8")).hexdigest()[:12]
            records.append(NetworkFlowRecord(
                observation_id=obs_id,
                flow_id=fid,
                source_id="ctu13_scenario1",
                dataset_version="ctu13-s1",
                event_timestamp=ts,
                event_timestamp_iso=ts_iso,
                ingestion_timestamp=ing_iso,
                src_id=src_id,
                dst_id=dst_id,
                protocol=proto,
                service_category=_service_from_port(dport, proto),
                direction=direction,
                duration_s=dur,
                packets=pkts,
                bytes_total=tot_bytes,
                bytes_in=dst_bytes,
                bytes_out=src_bytes,
                src_port=sport,
                dst_port=dport,
                connection_state=state,
                missing_fields=missing,
                quality_flags=qflags,
                authorization_id=authorization_id,
            ))

    return {
        "status": "OK",
        "source_id": "ctu13_scenario1",
        "records": records,
        "label_distribution": dict(label_counts),
        "stats": {
            "lines_read": min(max_lines, len(records) + dups + malformed),
            "flows_normalized": len(records),
            "duplicates_ignored": dups,
            "out_of_order_count": ooo,
            "malformed_skipped": malformed,
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        },
    }


def stream_lanl_dns(dataset_root: Path, *, max_lines: int = 500) -> dict[str, Any]:
    """Bounded stream of LANL DNS (`time,src_computer,resolved_computer`)."""
    t0 = time.perf_counter()
    path = dataset_root / "02_identity_security/lanl/dns/dns.txt.gz"
    if not path.exists():
        return {"status": "MISSING", "source_id": "lanl_dns", "aggregates": []}

    windows: dict[int, dict[str, Any]] = {}
    lines_read = 0
    malformed = 0
    max_lines = max(1, min(int(max_lines), 5000))

    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as fh:
        for idx, line in enumerate(fh):
            if idx >= max_lines:
                break
            lines_read += 1
            parts = line.strip().split(",")
            if len(parts) < 3:
                malformed += 1
                continue
            ts = _safe_float(parts[0])
            if ts is None:
                malformed += 1
                continue
            bucket = int(ts // 300) * 300
            src_h = pseudonymize(parts[1], "host", namespace="lanl_dns")
            res_h = pseudonymize(parts[2], "dns_tgt", namespace="lanl_dns")
            w = windows.setdefault(bucket, {"queries": 0, "sources": set(), "targets": set(), "per_src": Counter()})
            w["queries"] += 1
            w["sources"].add(src_h)
            w["targets"].add(res_h)
            w["per_src"][src_h] += 1

    now_iso = _now_iso()
    aggs: list[dict[str, Any]] = []
    for bucket in sorted(windows.keys()):
        w = windows[bucket]
        top_cnt = w["per_src"].most_common(1)[0][1] if w["per_src"] else 0
        aggs.append({
            "agg_id": f"dns_lanl_{bucket}",
            "source_id": "lanl_dns",
            "window_label": f"t+{bucket}s..t+{bucket+300}s",
            "query_count": w["queries"],
            "unique_sources": len(w["sources"]),
            "unique_resolved_targets": len(w["targets"]),
            "failure_ratio": None,  # LANL DNS does not include response codes
            "details": {
                "timestamp_type": "relative_seconds",
                "nxdomain_available": False,
                "max_queries_single_source": top_cnt,
                "note": "Response codes / FQDN reputation unavailable in LANL dns.txt.gz; no fabricated NXDOMAIN rate.",
            },
            "created_at": now_iso,
        })

    return {
        "status": "OK",
        "source_id": "lanl_dns",
        "aggregates": aggs,
        "stats": {
            "lines_read": lines_read,
            "malformed_skipped": malformed,
            "windows_emitted": len(aggs),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        },
    }


def build_multi_window_aggregates(records: list[NetworkFlowRecord], *, source_id: str) -> list[dict[str, Any]]:
    """Aggregate normalized flows into exact 10s, 60s, 300s, 900s, 3600s windows."""
    if not records:
        return []
    out: list[dict[str, Any]] = []
    for win_s in AGGREGATION_WINDOWS_S:
        buckets: dict[int, list[NetworkFlowRecord]] = defaultdict(list)
        for r in records:
            if r.event_timestamp is None:
                continue
            b = int(r.event_timestamp // win_s) * win_s
            buckets[b].append(r)

        for b in sorted(buckets.keys()):
            items = buckets[b]
            proto_c = Counter(x.protocol for x in items)
            svc_c = Counter(x.service_category for x in items)
            pairs = {(x.src_id, x.dst_id) for x in items}
            pkts = sum(x.packets for x in items if x.packets is not None)
            nbytes = sum(x.bytes_total for x in items if x.bytes_total is not None)
            known_state = [x for x in items if x.connection_state not in {"UNKNOWN", ""}]
            fail_cnt = sum(1 for x in known_state if any(t in x.connection_state for t in ("RST", "REJ", "FAIL", "INT")))
            fail_ratio = round(fail_cnt / len(known_state), 4) if known_state else None
            iso_start = items[0].event_timestamp_iso
            out.append({
                "window_id": f"win_{source_id}_{win_s}s_{b}",
                "source_id": source_id,
                "window_seconds": win_s,
                "window_start_ts": float(b),
                "window_start_iso": iso_start,
                "flow_count": len(items),
                "total_packets": pkts,
                "total_bytes": nbytes,
                "active_pairs": len(pairs),
                "failure_ratio": fail_ratio,
                "protocol_dist": dict(proto_c),
                "service_dist": dict(svc_c),
                "metrics": {
                    "avg_bytes_per_flow": round(nbytes / len(items), 2) if items else 0.0,
                    "avg_packets_per_flow": round(pkts / len(items), 2) if items else 0.0,
                    "unique_sources": len({x.src_id for x in items}),
                    "unique_destinations": len({x.dst_id for x in items}),
                    "out_of_order_flows": sum(1 for x in items if "OUT_OF_ORDER" in x.quality_flags),
                },
            })
    return out


def build_devices_and_topology(records: list[NetworkFlowRecord], *, source_id: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build passive pseudonymized device inventory & communication topology graph."""
    devs: dict[str, dict[str, Any]] = {}
    edges: dict[tuple[str, str, str], dict[str, Any]] = {}

    for r in records:
        for did, role in ((r.src_id, "client"), (r.dst_id, "server")):
            d = devs.setdefault(did, {
                "device_id": did,
                "classification": DeviceClassification.HISTORICAL_DEVICE.value,
                "source_id": source_id,
                "first_seen_iso": r.event_timestamp_iso,
                "last_seen_iso": r.event_timestamp_iso,
                "flow_count": 0,
                "bytes_total": 0,
                "device_category": "UNKNOWN_ROLE",
                "confidence": "MODERATE",
                "endpoint_ref": None,
                "metadata": {"services": set(), "roles": set(), "pseudonymous": True},
            })
            d["flow_count"] += 1
            d["bytes_total"] += r.bytes_total or 0
            d["metadata"]["services"].add(r.service_category)
            d["metadata"]["roles"].add(role)
            if r.event_timestamp_iso:
                d["last_seen_iso"] = r.event_timestamp_iso

        ekey = (r.src_id, r.dst_id, r.service_category)
        e = edges.setdefault(ekey, {
            "edge_id": "edge_" + hashlib.sha256(f"{source_id}|{r.src_id}|{r.dst_id}|{r.service_category}".encode("utf-8")).hexdigest()[:14],
            "src_id": r.src_id,
            "dst_id": r.dst_id,
            "service_category": r.service_category,
            "source_id": source_id,
            "flow_count": 0,
            "bytes_total": 0,
            "first_seen_iso": r.event_timestamp_iso,
            "last_seen_iso": r.event_timestamp_iso,
            "relationship_type": "OBSERVED_COMMUNICATION",
            "confidence": "OBSERVED",
        })
        e["flow_count"] += 1
        e["bytes_total"] += r.bytes_total or 0
        if r.event_timestamp_iso:
            e["last_seen_iso"] = r.event_timestamp_iso

    dev_list: list[dict[str, Any]] = []
    for d in devs.values():
        svcs = sorted(d["metadata"]["services"])
        roles = sorted(d["metadata"]["roles"])
        if any(s in {"DNS", "LDAP", "LDAPS", "KERBEROS"} for s in svcs) and "server" in roles:
            cat = "IDENTITY_OR_DNS_SERVICE"
        elif any(s in {"HTTP", "HTTPS", "SSH", "SMB", "RDP"} for s in svcs) and "server" in roles:
            cat = "NETWORK_SERVICE_HOST"
        else:
            cat = "ENDPOINT_CANDIDATE"
        d["device_category"] = cat
        d["metadata"] = {"services": svcs[:10], "roles": roles, "pseudonymous": True}
        dev_list.append(d)

    return dev_list, list(edges.values())


def generate_benign_fixture_flows(count: int = 40) -> list[NetworkFlowRecord]:
    """Deterministic benign synthetic fixture (clearly marked SIMULATED/CONTROLLED_FIXTURE)."""
    base_ts = 1700000000.0
    ing = _now_iso()
    out: list[NetworkFlowRecord] = []
    for i in range(max(1, min(count, 200))):
        ts = base_ts + i * 15.0
        dt_iso = datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        src = pseudonymize(f"sim_workstation_{i % 4}", "sim")
        dst = pseudonymize("sim_gateway_dns" if i % 3 == 0 else "sim_app_server", "sim")
        dport = 53 if i % 3 == 0 else 443
        proto = "UDP" if dport == 53 else "TCP"
        obs_id = _flow_obs_id("benign_fixture", ts, src, dst, proto, dport, 1200 + i * 17, 8 + (i % 5))
        out.append(NetworkFlowRecord(
            observation_id=obs_id,
            flow_id=f"fl_sim_{i % 6}",
            source_id="benign_fixture",
            dataset_version="sim-v1",
            event_timestamp=ts,
            event_timestamp_iso=dt_iso,
            ingestion_timestamp=ing,
            src_id=src,
            dst_id=dst,
            protocol=proto,
            service_category=_service_from_port(dport, proto),
            direction="OUTBOUND",
            duration_s=0.45 + (i % 4) * 0.1,
            packets=8 + (i % 5),
            bytes_total=1200 + i * 17,
            src_port=49152 + i,
            dst_port=dport,
            connection_state="ESTABLISHED",
            quality_flags=["SIMULATED_CONTROLLED_FIXTURE"],
        ))
    return out
