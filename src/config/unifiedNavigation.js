/**
 * Centralized 15-Domain Unified Navigation Registry (Phase 9.19.2).
 *
 * Maps ALL existing legacy NAV_GROUPS and route IDs into 15 enterprise domains
 * with ZERO deleted routes, preserving every bookmark, deep link, and legacy fallback.
 */
import { NAV_GROUPS } from './navigation';

export const UNIFIED_DOMAINS = [
  { id: 'u_01_command_centre', label: '01 Command Centre', match: ['command_centre', 'platform_foundation'] },
  { id: 'u_02_sec_ops', label: '02 Security Operations', match: ['unified_incident_intelligence'] },
  { id: 'u_03_threat_intel', label: '03 Threat Intelligence', match: ['threat_intelligence_v3'] },
  { id: 'u_04_vuln_mgmt', label: '04 Vulnerability Management', match: ['vulnerability_intelligence', 'code_security', 'source_code_intelligence'] },
  {
    id: 'u_05_endpoint_sec',
    label: '05 Endpoint Security',
    match: ['endpoint_defence', 'endpoint_intelligence_v3', 'endpoint_protection', 'malware_protection'],
    itemFilter: { self_healing_fw: ['endpoint_isolation_centre', 'recovery_reintegration', 'containment_history_audit'] },
  },
  {
    id: 'u_06_network_sec',
    label: '06 Network Security',
    match: ['network_intelligence_v3'],
    itemFilter: { self_healing_fw: ['firewall_overview', 'firewall_rules', 'connection_intel', 'defensive_blocking', 'network_healing', 'firewall_audit'] },
  },
  { id: 'u_07_identity_sec', label: '07 Identity Security', match: ['identity_intelligence_v3', 'identity_governance'] },
  { id: 'u_08_detection_eng', label: '08 Detection Engineering', match: ['detection_engineering_v3'] },
  { id: 'u_09_ai_intel', label: '09 AI Intelligence', match: ['ai_intelligence', 'anomaly_intelligence_v3', 'predictive_intelligence_centre', 'predictive_world_model', 'action_world_model'] },
  {
    id: 'u_10_cyberheal',
    label: '10 CyberHeal',
    match: ['cyberheal', 'cyberheal_orchestration', 'autonomous_cyber_defence', 'application_self_healing', 'predictive_self_healing'],
    itemFilter: { self_healing_fw: ['os_health_diagnostics', 'application_recovery', 'service_recovery', 'system_integrity_config', 'system_healing_centre', 'recovery_history_audit'] },
  },
  { id: 'u_11_digital_twin', label: '11 Digital Twin', match: ['unified_digital_twin'] },
  { id: 'u_12_research_ml', label: '12 Research & ML', match: ['ml_governance', 'analytics'] },
  {
    id: 'u_13_data_mgmt',
    label: '13 Data Management',
    match: ['data_engineering', 'backup_disaster_recovery'],
    itemFilter: { self_healing_fw: ['backup_overview', 'backup_management', 'ransomware_intelligence', 'recovery_point_explorer', 'automated_data_recovery', 'disaster_recovery_audit'] },
  },
  { id: 'u_14_validation_lab', label: '14 Validation Lab', match: ['validation_lab'] },
  { id: 'u_15_admin', label: '15 Administration', match: ['system'] },
];

export function buildUnifiedNavGroups() {
  const byLegacyGroup = new Map();
  NAV_GROUPS.forEach((g) => byLegacyGroup.set(g.id, g));
  const usedRouteIds = new Set();

  const unified = UNIFIED_DOMAINS.map((dom) => {
    const items = [];
    dom.match.forEach((gid) => {
      const g = byLegacyGroup.get(gid);
      if (g) {
        g.items.forEach((it) => {
          if (!usedRouteIds.has(it.id)) {
            usedRouteIds.add(it.id);
            items.push({ ...it, legacyGroupId: g.id, legacyGroupLabel: g.label });
          }
        });
      }
    });
    if (dom.itemFilter) {
      Object.entries(dom.itemFilter).forEach(([gid, allowedIds]) => {
        const g = byLegacyGroup.get(gid);
        if (!g) return;
        const allow = new Set(allowedIds);
        g.items.forEach((it) => {
          if (allow.has(it.id) && !usedRouteIds.has(it.id)) {
            usedRouteIds.add(it.id);
            items.push({ ...it, legacyGroupId: g.id, legacyGroupLabel: g.label });
          }
        });
      });
    }
    return { id: dom.id, label: dom.label, items };
  });

  // Safety fallback: preserve any unmapped route verbatim inside Administration so 0 routes are ever dropped
  const unmappedItems = [];
  NAV_GROUPS.forEach((g) => {
    g.items.forEach((it) => {
      if (!usedRouteIds.has(it.id)) {
        usedRouteIds.add(it.id);
        unmappedItems.push({ ...it, legacyGroupId: g.id, legacyGroupLabel: g.label, unmappedFallback: true });
      }
    });
  });
  if (unmappedItems.length > 0) {
    unified[unified.length - 1].items.push(...unmappedItems);
  }
  return unified.filter((g) => g.items.length > 0);
}

export const UNIFIED_NAV_GROUPS = buildUnifiedNavGroups();

const _ROUTE_TO_UNIFIED = new Map();
UNIFIED_NAV_GROUPS.forEach((ug) => {
  ug.items.forEach((it) => _ROUTE_TO_UNIFIED.set(it.id, ug));
});

export function getUnifiedDomainForRoute(routeId) {
  return _ROUTE_TO_UNIFIED.get(routeId) || null;
}

export function getRouteMigrationMap() {
  const map = [];
  UNIFIED_NAV_GROUPS.forEach((ug) => {
    ug.items.forEach((it) => {
      map.push({
        route_id: it.id,
        label: it.label,
        legacy_group: it.legacyGroupId || 'unknown',
        unified_domain: ug.id,
        unified_label: ug.label,
        unmapped_fallback: Boolean(it.unmappedFallback),
      });
    });
  });
  return map;
}

export function getWorkspaceSummary() {
  const migration = getRouteMigrationMap();
  const workspaces = new Set(migration.map((m) => `${m.unified_domain}:${m.legacy_group}`));
  return {
    domain_count: UNIFIED_NAV_GROUPS.length,
    workspace_count: workspaces.size,
    route_count: migration.length,
    unmapped_fallback_count: migration.filter((m) => m.unmapped_fallback).length,
  };
}
