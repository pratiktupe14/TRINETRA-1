"""11 Read-Only Domain Adapters & Typed Operational Dependency Graph (Phase 9.17).

Reuses Phases 9.0-9.16 by stable reference (zero duplicate source datasets, zero
offensive route discovery, strict cross-tenant isolation, no display-name merges).
"""

from __future__ import annotations

import time
from collections import deque
from typing import Any

from .config import EntityCategory, EvidenceClass, RelationshipType
from .models import TwinEntity, TwinRelationship


def resolve_entity_key(entity: TwinEntity) -> str:
    """Stable composite key preventing cross-tenant merging or display-name collisions."""
    return f"{entity.tenant_namespace}::{entity.source_namespace}::{entity.entity_id}"


def build_unified_twin_seed(tenant_namespace: str = "tenant_research_default") -> tuple[list[TwinEntity], list[TwinRelationship]]:
    """Construct an honest, declared-fixture unified multi-domain twin seed."""
    now = time.time()
    ents = [
        TwinEntity(entity_id="ep_win_01", display_label="Local Workstation (Read-Only)", source_namespace="p9_4_endpoint", tenant_namespace=tenant_namespace, domain="endpoint", category=EntityCategory.ENDPOINT, source_ref="phase9_4:local_ep", evidence_class=EvidenceClass.OBSERVED, observed_ts=now, state="HEALTHY"),
        TwinEntity(entity_id="prov_def_01", display_label="Microsoft Defender (RO)", source_namespace="p9_15_epr", tenant_namespace=tenant_namespace, domain="endpoint", category=EntityCategory.SECURITY_PROVIDER, source_ref="phase9_15:prov_defender", evidence_class=EvidenceClass.OBSERVED, observed_ts=now, state="READ_ONLY_DISABLED"),
        TwinEntity(entity_id="net_seg_01", display_label="Loopback Research Segment", source_namespace="p9_5_network", tenant_namespace=tenant_namespace, domain="network", category=EntityCategory.NETWORK_SEGMENT, source_ref="phase9_5:seg_loopback", evidence_class=EvidenceClass.SIMULATED, observed_ts=now, state="HEALTHY"),
        TwinEntity(entity_id="id_svc_01", display_label="svc_etl (Synthetic)", source_namespace="p9_16_igv", tenant_namespace=tenant_namespace, domain="identity", category=EntityCategory.SERVICE_ACCOUNT, source_ref="phase9_16:svc_etl", evidence_class=EvidenceClass.SIMULATED, observed_ts=now, state="REVIEW_REQUIRED", confidence_note="Synthetic fixture identity; MFA UNKNOWN"),
        TwinEntity(entity_id="role_ops_01", display_label="Fixture Ops Role", source_namespace="p9_16_igv", tenant_namespace=tenant_namespace, domain="identity", category=EntityCategory.ROLE, source_ref="phase9_16:role_ops", evidence_class=EvidenceClass.SIMULATED, observed_ts=now, state="ACTIVE"),
        TwinEntity(entity_id="app_api_01", display_label="FastAPI Fixture App", source_namespace="p9_12_ar", tenant_namespace=tenant_namespace, domain="application", category=EntityCategory.APPLICATION, source_ref="phase9_12:app_fastapi_fix", evidence_class=EvidenceClass.OBSERVED, observed_ts=now, state="HEALTHY"),
        TwinEntity(entity_id="db_sqlite_01", display_label="Temp SQLite Fixture DB", source_namespace="p9_12_ar", tenant_namespace=tenant_namespace, domain="database", category=EntityCategory.DATABASE, source_ref="phase9_12:app_sqlite_tmp", evidence_class=EvidenceClass.OBSERVED, observed_ts=now, state="HEALTHY"),
        TwinEntity(entity_id="pkg_req_01", display_label="requests==2.31.0 (Fixture)", source_namespace="p9_14_sci", tenant_namespace=tenant_namespace, domain="software", category=EntityCategory.SOFTWARE_PACKAGE, source_ref="phase9_14:pkg_requests", evidence_class=EvidenceClass.DERIVED, observed_ts=now, state="UPDATE_RECOMMENDED"),
        TwinEntity(entity_id="inc_01", display_label="Correlated Fixture Incident", source_namespace="p9_8_inci", tenant_namespace=tenant_namespace, domain="incident", category=EntityCategory.INCIDENT, source_ref="phase9_8:inc_fixture_01", evidence_class=EvidenceClass.DERIVED, observed_ts=now, state="UNDER_REVIEW"),
        TwinEntity(entity_id="bkp_full_01", display_label="Local Disposable Full Backup", source_namespace="p9_13_bdr", tenant_namespace=tenant_namespace, domain="backup", category=EntityCategory.BACKUP, source_ref="phase9_13:bkp_full_demo", evidence_class=EvidenceClass.OBSERVED, observed_ts=now, state="VERIFIED_LOCAL_ONLY"),
        TwinEntity(entity_id="rp_01", display_label="Verified Recovery Point v1", source_namespace="p9_13_bdr", tenant_namespace=tenant_namespace, domain="recovery", category=EntityCategory.RECOVERY_POINT, source_ref="phase9_13:rp_v1", evidence_class=EvidenceClass.OBSERVED, observed_ts=now, state="VERIFIED"),
        TwinEntity(entity_id="rplan_01", display_label="Governed Fixture Recovery Plan", source_namespace="p9_10_cho", tenant_namespace=tenant_namespace, domain="recovery", category=EntityCategory.RECOVERY_PLAN, source_ref="phase9_10:plan_demo", evidence_class=EvidenceClass.HUMAN_REVIEWED, observed_ts=now, state="READY_FIXTURE_ONLY"),
        TwinEntity(entity_id="pred_pwm_01", display_label="PWM Forecast K=1..10 (280-D)", source_namespace="p9_9_pwm", tenant_namespace=tenant_namespace, domain="predictive", category=EntityCategory.PREDICTION, source_ref="phase9_9:pwm_280d", evidence_class=EvidenceClass.PREDICTED, observed_ts=now, state="OOD_LIMITED", confidence_note="Observational only; NOT causal intervention prediction"),
        TwinEntity(entity_id="bsvc_01", display_label="Declared Research Portal Service", source_namespace="p9_17_bsvc", tenant_namespace=tenant_namespace, domain="business", category=EntityCategory.BUSINESS_SERVICE, source_ref="declared_fixture:bsvc_01", evidence_class=EvidenceClass.SIMULATED, observed_ts=now, state="CRITICAL_DECLARED"),
    ]
    rels = [
        TwinRelationship(rel_id="r01", src_id="ep_win_01", dst_id="prov_def_01", rel_type=RelationshipType.PROTECTED_BY, tenant_namespace=tenant_namespace, source_ref="p9_15", evidence_class=EvidenceClass.OBSERVED, observed_ts=now),
        TwinRelationship(rel_id="r02", src_id="app_api_01", dst_id="ep_win_01", rel_type=RelationshipType.HOSTED_ON, tenant_namespace=tenant_namespace, source_ref="p9_12", evidence_class=EvidenceClass.OBSERVED, observed_ts=now),
        TwinRelationship(rel_id="r03", src_id="app_api_01", dst_id="net_seg_01", rel_type=RelationshipType.CONNECTED_TO, tenant_namespace=tenant_namespace, source_ref="p9_5", evidence_class=EvidenceClass.SIMULATED, observed_ts=now),
        TwinRelationship(rel_id="r04", src_id="app_api_01", dst_id="db_sqlite_01", rel_type=RelationshipType.DEPENDS_ON, tenant_namespace=tenant_namespace, source_ref="p9_12", evidence_class=EvidenceClass.OBSERVED, observed_ts=now),
        TwinRelationship(rel_id="r05", src_id="app_api_01", dst_id="pkg_req_01", rel_type=RelationshipType.USES_SERVICE, tenant_namespace=tenant_namespace, source_ref="p9_14", evidence_class=EvidenceClass.DERIVED, observed_ts=now),
        TwinRelationship(rel_id="r06", src_id="id_svc_01", dst_id="role_ops_01", rel_type=RelationshipType.BELONGS_TO, tenant_namespace=tenant_namespace, source_ref="p9_16", evidence_class=EvidenceClass.SIMULATED, observed_ts=now),
        TwinRelationship(rel_id="r07", src_id="id_svc_01", dst_id="app_api_01", rel_type=RelationshipType.AUTHORIZED_FOR, tenant_namespace=tenant_namespace, source_ref="p9_16", evidence_class=EvidenceClass.SIMULATED, observed_ts=now),
        TwinRelationship(rel_id="r08", src_id="db_sqlite_01", dst_id="bkp_full_01", rel_type=RelationshipType.BACKED_UP_BY, tenant_namespace=tenant_namespace, source_ref="p9_13", evidence_class=EvidenceClass.OBSERVED, observed_ts=now),
        TwinRelationship(rel_id="r09", src_id="bkp_full_01", dst_id="rp_01", rel_type=RelationshipType.RESTORED_FROM, tenant_namespace=tenant_namespace, source_ref="p9_13", evidence_class=EvidenceClass.OBSERVED, observed_ts=now),
        TwinRelationship(rel_id="r10", src_id="inc_01", dst_id="app_api_01", rel_type=RelationshipType.RELATED_TO_INCIDENT, tenant_namespace=tenant_namespace, source_ref="p9_8", evidence_class=EvidenceClass.DERIVED, observed_ts=now),
        TwinRelationship(rel_id="r11", src_id="inc_01", dst_id="rplan_01", rel_type=RelationshipType.HAS_RECOVERY_PLAN, tenant_namespace=tenant_namespace, source_ref="p9_10", evidence_class=EvidenceClass.HUMAN_REVIEWED, observed_ts=now),
        TwinRelationship(rel_id="r12", src_id="bsvc_01", dst_id="app_api_01", rel_type=RelationshipType.DEPENDS_ON, tenant_namespace=tenant_namespace, source_ref="declared_fixture", evidence_class=EvidenceClass.SIMULATED, observed_ts=now),
        TwinRelationship(rel_id="r13", src_id="pred_pwm_01", dst_id="net_seg_01", rel_type=RelationshipType.OBSERVED_BY, tenant_namespace=tenant_namespace, source_ref="p9_9", evidence_class=EvidenceClass.PREDICTED, observed_ts=now),
    ]
    return ents, rels


class DependencyGraph:
    """Bounded private operational dependency graph (no offensive route discovery)."""

    def __init__(self, entities: list[TwinEntity], relationships: list[TwinRelationship], *, now_ts: float | None = None) -> None:
        now = now_ts if now_ts is not None else time.time()
        self.entities: dict[str, TwinEntity] = {e.entity_id: e for e in entities}
        self.edges: list[TwinRelationship] = []
        self.expired_edges: list[TwinRelationship] = []
        self.broken_refs: list[str] = []
        self.cross_tenant_blocked: int = 0
        seen_edge_keys: set[tuple[str, str, str]] = set()
        self.adj_out: dict[str, list[str]] = {e.entity_id: [] for e in entities}
        self.adj_in: dict[str, list[str]] = {e.entity_id: [] for e in entities}

        for r in relationships:
            if r.src_id not in self.entities or r.dst_id not in self.entities:
                self.broken_refs.append(r.rel_id)
                continue
            if self.entities[r.src_id].tenant_namespace != self.entities[r.dst_id].tenant_namespace:
                self.cross_tenant_blocked += 1
                continue
            if r.valid_until_ts is not None and r.valid_until_ts < now:
                self.expired_edges.append(r)
                continue
            key = (r.src_id, r.dst_id, r.rel_type.value)
            if key in seen_edge_keys:
                continue
            seen_edge_keys.add(key)
            self.edges.append(r)
            self.adj_out[r.src_id].append(r.dst_id)
            self.adj_in[r.dst_id].append(r.src_id)

    def detect_cycles(self) -> bool:
        color: dict[str, int] = {}
        for start in self.entities:
            if color.get(start, 0) != 0:
                continue
            stack: list[tuple[str, int]] = [(start, 0)]
            color[start] = 1
            while stack:
                node, idx = stack[-1]
                nbrs = self.adj_out.get(node, [])
                if idx < len(nbrs):
                    stack[-1] = (node, idx + 1)
                    nxt = nbrs[idx]
                    c = color.get(nxt, 0)
                    if c == 1:
                        return True
                    if c == 0:
                        color[nxt] = 1
                        stack.append((nxt, 0))
                else:
                    color[node] = 2
                    stack.pop()
        return False

    def dependents_of(self, entity_id: str, *, max_nodes: int = 500) -> list[str]:
        """Bounded BFS of upstream entities depending on entity_id."""
        if entity_id not in self.entities:
            return []
        seen = {entity_id}
        q = deque([entity_id])
        out: list[str] = []
        while q and len(out) < max_nodes:
            cur = q.popleft()
            for up in self.adj_in.get(cur, []):
                if up not in seen:
                    seen.add(up)
                    out.append(up)
                    q.append(up)
        return sorted(out)

    def connected_components(self) -> int:
        und: dict[str, set[str]] = {k: set() for k in self.entities}
        for e in self.edges:
            und[e.src_id].add(e.dst_id)
            und[e.dst_id].add(e.src_id)
        seen: set[str] = set()
        comps = 0
        for node in self.entities:
            if node in seen:
                continue
            comps += 1
            q = deque([node])
            seen.add(node)
            while q:
                c = q.popleft()
                for n in und[c]:
                    if n not in seen:
                        seen.add(n)
                        q.append(n)
        return comps
