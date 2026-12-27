import {
  LayoutDashboard,
  Activity,
  Share2,
  PlayCircle,
  Cpu,
  Radar,
  Server,
  ShieldAlert,
  Bot,
  ShieldCheck,
  UserCheck,
  CheckCircle2,
  BarChart3,
  FileSearch,
  FileText,
  Bell,
  HeartPulse,
  Settings,
  Monitor,
  HardDrive,
  ListTree,
  Cog,
  FileCheck2,
  Shield,
  ScrollText,
  Bug,
  Microscope,
  Archive,
  History,
  Flame,
  ListFilter,
  Network,
  ShieldBan,
  Wrench,
  RotateCcw,
  Code2,
  GitBranch,
  BugPlay,
  Package,
  KeyRound,
  Sparkles,
  FileDiff,
  ClipboardCheck,
} from 'lucide-react';

export const NAV_GROUPS = [
  {
    id: 'command_centre',
    label: 'COMMAND CENTRE',
    items: [
      {
        id: 'soc_overview',
        label: 'SOC Overview',
        icon: LayoutDashboard,
        description: 'Operational security KPIs, risk trajectory, hosts, and active approvals',
      },
      {
        id: 'network_monitoring',
        label: 'Network Monitoring',
        icon: Activity,
        description: 'Live/replayed flows, protocol analytics, flow inspector, and exports',
      },
      {
        id: 'network_topology',
        label: 'Network Topology',
        icon: Share2,
        description: 'Interactive host-communication graph with zoom, pan, and incident links',
      },
      {
        id: 'traffic_replay',
        label: 'Traffic Replay Studio',
        icon: PlayCircle,
        description: 'Deterministic PCAP replay, compatibility validation, and stream controls',
      },
    ],
  },
  {
    id: 'ai_intelligence',
    label: 'AI INTELLIGENCE',
    items: [
      {
        id: 'world_model',
        label: 'World Model',
        icon: Cpu,
        description: '280-D state explorer, k=1,3,5 horizons, residuals, attribution & benchmarks',
      },
      {
        id: 'threat_intelligence',
        label: 'Threat Intelligence',
        icon: Radar,
        description: '6-signal correlation, IOC feeds, stage mapping & evidence freshness',
      },
      {
        id: 'host_intelligence',
        label: 'Host Intelligence',
        icon: Server,
        description: 'Per-host telemetry profiles, thresholds, anomalies & connected peers',
      },
    ],
  },
  {
    id: 'endpoint_defence',
    label: 'ENDPOINT DEFENCE',
    items: [
      { id: 'endpoint_overview', label: 'Endpoint Overview', icon: Monitor, description: 'Read-only local endpoint health, resources, posture & collectors' },
      { id: 'device_inventory', label: 'Device Inventory', icon: HardDrive, description: 'Authorized endpoint registry, OS info & collector capabilities' },
      { id: 'process_monitoring', label: 'Process Monitoring', icon: ListTree, description: 'Read-only process metadata & connection counts (no kill/suspend)' },
      { id: 'service_health', label: 'Service Health', icon: Cog, description: 'Read-only Windows service inventory & startup configuration' },
      { id: 'file_integrity', label: 'File Integrity', icon: FileCheck2, description: 'SHA-256 baseline integrity monitoring for authorized directories' },
      { id: 'security_posture', label: 'Security Posture', icon: Shield, description: 'Read-only Antivirus & Firewall status discovery' },
      { id: 'endpoint_events', label: 'Endpoint Events', icon: ScrollText, description: 'Sanitized endpoint events & causal statistical anomalies' },
    ],
  },
  {
    id: 'malware_protection',
    label: 'MALWARE PROTECTION',
    items: [
      { id: 'malware_overview', label: 'Malware Protection', icon: Bug, description: 'Read-only AV provider status, real-time posture & detections' },
      { id: 'malware_investigation', label: 'Malware Investigation', icon: Microscope, description: 'Detection details, classification & correlated incidents' },
      { id: 'quarantine_centre', label: 'Quarantine Centre', icon: Archive, description: 'Simulated & provider-managed quarantine records (no permanent delete)' },
      { id: 'scan_history', label: 'Scan & History', icon: History, description: 'Authorized scan requests & verification outcomes' },
    ],
  },
  {
    id: 'self_healing_fw',
    label: 'SELF-HEALING',
    items: [
      { id: 'firewall_overview', label: 'Firewall Overview', icon: Flame, description: 'Read-only Windows Firewall profiles & managed rule summary' },
      { id: 'firewall_rules', label: 'Firewall Rules', icon: ListFilter, description: 'Searchable read-only firewall rule inventory & ownership' },
      { id: 'connection_intel', label: 'Connection Intelligence', icon: Network, description: 'Correlated socket-to-process relationships' },
      { id: 'defensive_blocking', label: 'Defensive Blocking', icon: ShieldBan, description: 'Governed simulated blocking & rule expiration' },
      { id: 'network_healing', label: 'Network Healing', icon: Wrench, description: 'Network healing verification & escalation outcomes' },
      { id: 'firewall_audit', label: 'Firewall Audit', icon: RotateCcw, description: 'Drift detection, ownership-bound rollback & audit trail' },
    ],
  },
  {
    id: 'code_security',
    label: 'CODE SECURITY',
    items: [
      { id: 'code_security_overview', label: 'Code Security Overview', icon: Code2, description: 'Scanner capabilities, repository posture & safe code healing KPIs' },
      { id: 'repository_management', label: 'Repository Management', icon: GitBranch, description: 'Authorized local repositories & Git baseline tracking' },
      { id: 'vulnerability_explorer', label: 'Vulnerability Explorer', icon: BugPlay, description: 'Deduplicated SAST findings with CWE mapping' },
      { id: 'dependency_security', label: 'Dependency Security', icon: Package, description: 'Parsed manifests & CycloneDX 1.5 SBOM snapshots' },
      { id: 'secret_detection', label: 'Secret Detection', icon: KeyRound, description: 'Strictly redacted secret findings & SHA-256 fingerprints' },
      { id: 'ai_code_healing', label: 'AI Code Healing', icon: Sparkles, description: 'Deterministic repair & isolated Git validation runs' },
      { id: 'patch_review', label: 'Patch Review', icon: FileDiff, description: 'Hash-verified unified diffs requiring human approval' },
      { id: 'code_security_audit', label: 'Code Security Audit', icon: ClipboardCheck, description: 'Sanitized code security events & rollback history' },
    ],
  },
  {
    id: 'cyberheal',
    label: 'CYBERHEAL',
    items: [
      {
        id: 'incident_management',
        label: 'Incident Management',
        icon: ShieldAlert,
        description: 'Incident queue, investigation timelines, RCA, plans, and verification',
      },
      {
        id: 'agent_command_centre',
        label: 'AI Agent Command Centre',
        icon: Bot,
        description: 'Real implemented CyberHeal agents, LangGraph flow, inputs & trace runs',
      },
      {
        id: 'guardian_safety',
        label: 'Guardian & Safety',
        icon: ShieldCheck,
        description: 'Safety policies, protected assets, blast-radius audits & policy gates',
      },
      {
        id: 'human_approvals',
        label: 'Human Approvals',
        icon: UserCheck,
        description: 'Pending authorization queue, plan hash integrity, simulation-only gating',
      },
      {
        id: 'response_verification',
        label: 'Response & Verification',
        icon: CheckCircle2,
        description: 'SAFE_MODE simulation lifecycle, TRR verification & evidence outcomes',
      },
    ],
  },
  {
    id: 'analytics',
    label: 'ANALYTICS',
    items: [
      {
        id: 'analytics_research',
        label: 'Analytics & Research',
        icon: BarChart3,
        description: 'Verified Phase 3.4.2 / 2.9 / 13 metrics, confusion matrices & limitations',
      },
      {
        id: 'security_events',
        label: 'Security Event Explorer',
        icon: FileSearch,
        description: 'Unified audit logs, streaming telemetry, traces & blockchain events',
      },
      {
        id: 'reports_audit',
        label: 'Reports & Audit',
        icon: FileText,
        description: 'Downloadable evaluation, threat intel, Guardian & audit reports',
      },
    ],
  },
  {
    id: 'system',
    label: 'SYSTEM',
    items: [
      {
        id: 'notifications',
        label: 'Notifications',
        icon: Bell,
        description: 'Backend event alerts, unread tracking & direct incident navigation',
      },
      {
        id: 'system_health',
        label: 'System Health',
        icon: HeartPulse,
        description: 'API, WebSocket, checkpoint integrity, dataset & resource telemetry',
      },
      {
        id: 'settings',
        label: 'Settings',
        icon: Settings,
        description: 'Workspace density, chart controls, notification rules & read-only SAFE_MODE',
      },
    ],
  },
];

export const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((group) =>
  group.items.map((item) => ({
    ...item,
    groupId: group.id,
    groupLabel: group.label,
  }))
);

export function findNavItem(id) {
  return ALL_NAV_ITEMS.find((item) => item.id === id) || ALL_NAV_ITEMS[0];
}
