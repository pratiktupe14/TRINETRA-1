/**
 * Centralized 15-Domain Unified Navigation Registry (Phase 9.19.2).
 *
 * Maps ALL existing legacy NAV_GROUPS and route IDs into 15 enterprise domains
 * with ZERO deleted routes, preserving every bookmark, deep link, and legacy fallback.
 */
import { NAV_GROUPS } from './navigation';

export const UNIFIED_DOMAINS = [
  { id: 'u_01_command_centre', label: '01 Command Centre', match: ['command_centre', 'platform_foundation'] },
  { id: 'u_02_sec_ops', label: '02 Security Operations', match: ['incident_management', 'unified_incident_intelligence', 'human_approvals', 'notifications'] },
  { id: 'u_03_threat_intel', label: '03 Threat Intelligence', match: ['threat_intelligence', 'threat_intelligence_v3'] },
  { id: 'u_04_vuln_mgmt', label: '04 Vulnerability Management', match: ['vulnerability_intelligence', 'code_security', 'source_code_intelligence'] },
  { id: 'u_05_endpoint_sec', label: '05 Endpoint Security', match: ['host_intelligence', 'endpoint_defence', 'endpoint_intelligence_v3', 'endpoint_protection', 'malware_protection'] },
  { id: 'u_06_network_sec', label: '06 Network Security', match: ['network_intelligence_v3'] },
  { id: 'u_07_identity_sec', label: '07 Identity Security', match: ['identity_intelligence_v3', 'identity_governance'] },
  { id: 'u_08_detection_eng', label: '08 Detection Engineering', match: ['detection_engineering_v3'] },
  { id: 'u_09_ai_intel', label: '09 AI Intelligence', match: ['ai_intelligence', 'anomaly_intelligence_v3', 'predictive_intelligence_centre', 'predictive_world_model'] },
  { id: 'u_10_cyberheal', label: '10 CyberHeal', match: ['cyberheal', 'cyberheal_orchestration', 'autonomous_cyber_defence', 'application_self_healing', 'self_healing_fw', 'predictive_self_healing'] },
  { id: 'u_11_digital_twin', label: '11 Digital Twin', match: ['unified_digital_twin'] },
  { id: 'u_12_research_ml', label: '12 Research & ML', match: ['ml_governance', 'analytics'] },
  { id: 'u_13_data_mgmt', label: '13 Data Management', match: ['data_engineering', 'backup_disaster_recovery'] },
  { id: 'u_14_validation_lab', label: '14 Validation Lab', match: ['validation_lab'] },
  { id: 'u_15_admin', label: '15 Administration', match: ['system', 'system_health'] },
];

export function buildUnifiedNavGroups() {
  const byLegacyGroup = new Map();
  NAV_GROUPS.forEach((g) => byLegacyGroup.set(g.id, g));
  const used = new Set();

  const unified = UNIFIED_DOMAINS.map((dom) => {
    const items = [];
    dom.match.forEach((gid) => {
      const g = byLegacyGroup.get(gid);
      if (g) {
        used.add(gid);
        g.items.forEach((it) => items.push({ ...it, legacyGroupId: g.id, legacyGroupLabel: g.label }));
      }
    });
    return { id: dom.id, label: dom.label, items };
  });

  // Preserve any unmapped legacy group verbatim inside Administration so 0 routes are ever dropped
  const unmappedItems = [];
  NAV_GROUPS.forEach((g) => {
    if (!used.has(g.id)) {
      g.items.forEach((it) => unmappedItems.push({ ...it, legacyGroupId: g.id, legacyGroupLabel: g.label }));
    }
  });
  if (unmappedItems.length > 0) {
    unified[unified.length - 1].items.push(...unmappedItems);
  }
  return unified.filter((g) => g.items.length > 0);
}

export const UNIFIED_NAV_GROUPS = buildUnifiedNavGroups();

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
      });
    });
  });
  return map;
}
