import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Download,
  FileText,
  History,
  Layers,
  Lock,
  Play,
  RefreshCw,
  RotateCcw,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  KpiCard,
  NoticeBanner,
  SeverityBadge,
  SkeletonTable,
  StatusBadge,
  Tabs,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { API_BASE, apiFetch, formatTimestamp } from '../utils/api';

const DETAIL_TABS = [
  { id: 'overview', label: 'Overview & Reports' },
  { id: 'timeline', label: 'Agent Timeline' },
  { id: 'evidence', label: 'Evidence & Provenance' },
  { id: 'rca', label: 'Root Cause Hypotheses' },
  { id: 'proposal', label: 'Response Proposal' },
  { id: 'guardian', label: 'Guardian & Blast Radius' },
  { id: 'approvals', label: 'Human Approvals' },
  { id: 'execution', label: 'Simulation Execution' },
  { id: 'verification', label: 'Verification & Rollback' },
  { id: 'rlm', label: 'Reflective Learning' },
  { id: 'audit', label: 'Audit & Hash Chain' },
];

const parseJsonSafe = (val, fallback) => {
  if (val === null || val === undefined) return fallback;
  if (typeof val !== 'string') return val;
  try {
    return JSON.parse(val);
  } catch {
    return fallback;
  }
};

export default function IncidentManagementPage({ initialIncidentId, onNavigate, refreshSignal }) {
  const [incidents, setIncidents] = useState([]);
  const [selectedId, setSelectedId] = useState(initialIncidentId || null);
  const [dossier, setDossier] = useState(null);
  const [activeTab, setActiveTab] = useState('overview');
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [error, setError] = useState(null);
  const [actionMsg, setActionMsg] = useState(null);

  // Filters
  const [searchQuery, setSearchQuery] = useState('');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [sessionFilter, setSessionFilter] = useState('');

  const [rollbackBusy, setRollbackBusy] = useState(false);
  const [rlmBusyId, setRlmBusyId] = useState(null);
  const [similarData, setSimilarData] = useState(null);

  const loadIncidents = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (searchQuery.trim()) params.set('search', searchQuery.trim());
      if (statusFilter !== 'ALL') params.set('status', statusFilter);
      if (severityFilter !== 'ALL') params.set('severity', severityFilter);
      if (sessionFilter.trim()) params.set('session_id', sessionFilter.trim());
      params.set('limit', '200');
      const res = await apiFetch(`/api/v1/incidents/filter?${params.toString()}`);
      const list = res?.incidents || [];
      setIncidents(list);
      if (initialIncidentId) {
        setSelectedId(initialIncidentId);
      } else if (!selectedId && list.length > 0) {
        setSelectedId(list[0].id);
      }
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [initialIncidentId, selectedId, searchQuery, statusFilter, severityFilter, sessionFilter]);

  const loadDossier = useCallback(async (incId) => {
    if (!incId) return;
    setDetailLoading(true);
    try {
      const [res, simRes] = await Promise.all([
        apiFetch(`/api/v1/incidents/${encodeURIComponent(incId)}/dossier`),
        apiFetch(`/api/v1/rlm/similar?incident_id=${encodeURIComponent(incId)}&top_k=3`).catch(() => null),
      ]);
      setDossier(res);
      setSimilarData(simRes);
    } catch {
      try {
        const inc = await apiFetch(`/api/v1/incidents/${encodeURIComponent(incId)}`);
        setDossier({
          incident: inc,
          evidence: [],
          agent_executions: [],
          proposals: [],
          guardian_decisions: [],
          approvals: [],
          executions: [],
          verifications: [],
          audit_events: [],
          rlm_records: [],
        });
      } catch {
        setDossier(null);
      }
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    loadIncidents();
  }, [loadIncidents, refreshSignal]);

  useEffect(() => {
    if (initialIncidentId) setSelectedId(initialIncidentId);
  }, [initialIncidentId]);

  useEffect(() => {
    if (selectedId) loadDossier(selectedId);
  }, [selectedId, loadDossier, refreshSignal]);

  const handleSimulatedRollback = async () => {
    if (!selectedId) return;
    setRollbackBusy(true);
    setActionMsg(null);
    try {
      const res = await apiFetch(`/api/v1/incidents/${encodeURIComponent(selectedId)}/rollback`, {
        method: 'POST',
        body: JSON.stringify({
          operator_id: 'SOC_Operator_UI',
          reason: 'Manual operator-triggered isolated SAFE_MODE simulation rollback verification',
          simulate_rollback_failure: false,
        }),
      });
      setActionMsg(`Simulated rollback completed (incident status: ${res.incident_status}).`);
      await loadIncidents();
      await loadDossier(selectedId);
    } catch (err) {
      setError(`Simulated rollback failed cleanly: ${err.message || err}`);
    } finally {
      setRollbackBusy(false);
    }
  };

  const handleRlmReview = async (recordId, newStatus) => {
    setRlmBusyId(recordId);
    try {
      await apiFetch(`/api/v1/rlm/records/${encodeURIComponent(recordId)}/review`, {
        method: 'POST',
        body: JSON.stringify({
          operator_id: 'SOC_Analyst_Reviewer',
          review_status: newStatus,
          notes: `Reviewed via Incident Dossier tab -> ${newStatus}`,
        }),
      });
      await loadDossier(selectedId);
      setActionMsg(`RLM record ${recordId} marked ${newStatus} (offline research governance only).`);
    } catch (err) {
      setError(`RLM review update failed: ${err.message || err}`);
    } finally {
      setRlmBusyId(null);
    }
  };

  const kpis = useMemo(() => {
    const counts = {
      total: incidents.length,
      pending: 0,
      blocked: 0,
      verified: 0,
      escalated: 0,
    };
    incidents.forEach((i) => {
      const st = String(i.status || '').toUpperCase();
      if (st.includes('PENDING')) counts.pending += 1;
      if (st.includes('BLOCKED')) counts.blocked += 1;
      if (st === 'RESOLVED' || st.includes('VERIFIED')) counts.verified += 1;
      if (st.includes('ESCALATED') || st.includes('FAILED') || st.includes('ROLLED_BACK')) counts.escalated += 1;
    });
    return counts;
  }, [incidents]);

  const inc = dossier?.incident || incidents.find((i) => i.id === selectedId) || null;
  const evidence = dossier?.evidence || [];
  const agentExecs = dossier?.agent_executions || [];
  const proposals = dossier?.proposals || [];
  const guardianDecs = dossier?.guardian_decisions || [];
  const approvals = dossier?.approvals || [];
  const executions = dossier?.simulations || dossier?.executions || [];
  const verifications = dossier?.verifications || [];
  const auditEvents = dossier?.audit_events || [];
  const rlmRecords = dossier?.rlm_records || [];

  const tabCounts = {
    overview: 1,
    timeline: agentExecs.length || inc?.logs?.length || 0,
    evidence: evidence.length,
    rca: inc?.root_causes?.length || 0,
    proposal: proposals.length || inc?.remediation_plan?.length || 0,
    guardian: guardianDecs.length,
    approvals: approvals.length,
    execution: executions.length,
    verification: verifications.length,
    rlm: rlmRecords.length,
    audit: auditEvents.length,
  };

  const exportUrl = (fmt) =>
    inc ? `${API_BASE}/api/v1/incidents/${encodeURIComponent(inc.id)}/report?format=${fmt}` : '#';

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Incident Management</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            SQLite-persisted CyberHeal incident lifecycle, evidence provenance, 18-check Guardian gates, isolated SAFE_MODE simulation, verification, and hash-linked audit dossiers.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone="emerald">SAFE_MODE=True</Badge>
          <Button variant="secondary" size="sm" onClick={() => { loadIncidents(); if (selectedId) loadDossier(selectedId); }}>
            <RefreshCw size={13} /> Refresh Dossier
          </Button>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadIncidents} />
      {actionMsg && (
        <NoticeBanner tone="blue" icon={CheckCircle2} title="CyberHeal Operation Updated">
          {actionMsg}
        </NoticeBanner>
      )}

      {/* Summary KPIs */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
        <KpiCard label="Total Incidents" value={kpis.total} subtext="Persisted SQLite store" icon={Layers} tone="blue" />
        <KpiCard label="Awaiting Approval" value={kpis.pending} subtext="Human authorization gate" icon={UserCheck} tone="amber" />
        <KpiCard label="Blocked by Guardian" value={kpis.blocked} subtext="Safety / asset / evidence gate" icon={ShieldAlert} tone="red" />
        <KpiCard label="Verified Simulated" value={kpis.verified} subtext="Isolated simulation only" icon={ShieldCheck} tone="emerald" />
        <KpiCard label="Escalated / Rollback" value={kpis.escalated} subtext="Non-resolved / operator review" icon={Activity} tone="slate" />
      </div>

      {/* Filters */}
      <Card>
        <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5 text-xs">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search incident ID, host IP, title, stage..."
            className="md:col-span-5 px-3 py-1.5 rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
          />
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            aria-label="Filter incident status"
            className="md:col-span-3 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
          >
            <option value="ALL">All Lifecycle Statuses</option>
            <option value="OPEN">OPEN</option>
            <option value="DETECTED">DETECTED</option>
            <option value="INVESTIGATING">INVESTIGATING</option>
            <option value="DIAGNOSED">DIAGNOSED</option>
            <option value="RESPONSE_PLANNED">RESPONSE_PLANNED</option>
            <option value="GUARDIAN_REVIEW">GUARDIAN_REVIEW</option>
            <option value="PENDING_APPROVAL">PENDING_APPROVAL</option>
            <option value="BLOCKED_BY_GUARDIAN">BLOCKED_BY_GUARDIAN</option>
            <option value="REMEDIATING">REMEDIATING</option>
            <option value="VERIFYING">VERIFYING</option>
            <option value="RESOLVED">RESOLVED</option>
            <option value="RESOLVED_SIMULATED">RESOLVED_SIMULATED</option>
            <option value="APPROVAL_PENDING">APPROVAL_PENDING</option>
            <option value="REJECTED">REJECTED</option>
            <option value="REJECTED_BY_HUMAN">REJECTED_BY_HUMAN</option>
            <option value="VERIFIED_SIMULATED">VERIFIED_SIMULATED</option>
            <option value="SIMULATION_FAILED">SIMULATION_FAILED</option>
            <option value="VERIFICATION_FAILED">VERIFICATION_FAILED</option>
            <option value="VERIFICATION_INCONCLUSIVE">VERIFICATION_INCONCLUSIVE</option>
            <option value="ROLLED_BACK_SIMULATED">ROLLED_BACK_SIMULATED</option>
            <option value="ROLLED_BACK_LAB_ISOLATED">ROLLED_BACK_LAB_ISOLATED</option>
            <option value="CLOSED_WITH_LIMITATIONS">CLOSED_WITH_LIMITATIONS</option>
            <option value="ESCALATED">ESCALATED</option>
            <option value="INTERRUPTED_BY_RESTART">INTERRUPTED_BY_RESTART</option>
          </select>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            aria-label="Filter incident severity"
            className="md:col-span-2 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white"
          >
            <option value="ALL">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="LOW">LOW</option>
          </select>
          <input
            type="text"
            value={sessionFilter}
            onChange={(e) => setSessionFilter(e.target.value)}
            placeholder="Replay session ID..."
            className="md:col-span-2 px-2.5 py-1.5 rounded-lg border border-slate-200 font-mono"
          />
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Left Incident Queue */}
        <Card className="lg:col-span-4">
          <CardHeader title={`Incident Queue (${incidents.length})`} subtitle="Select any incident to open its 11-tab dossier" />
          {loading && incidents.length === 0 ? (
            <SkeletonTable rows={6} />
          ) : (
            <DataTable
              searchable={false}
              rows={incidents}
              rowKey={(r) => r.id}
              selectedRowKey={selectedId}
              onRowClick={(r) => setSelectedId(r.id)}
              pageSize={9}
              columns={[
                {
                  key: 'id',
                  label: 'Incident',
                  render: (r) => (
                    <div className="min-w-0">
                      <div className="font-mono font-semibold text-slate-900 truncate">{r.id}</div>
                      <div className="text-[11px] text-slate-500 truncate max-w-[165px]">{r.title}</div>
                      <div className="font-mono text-[10px] text-slate-400">{r.target_ip || r.source_ip}</div>
                    </div>
                  ),
                },
                {
                  key: 'severity',
                  label: 'Severity',
                  render: (r) => <SeverityBadge severity={r.severity} />,
                },
                {
                  key: 'status',
                  label: 'Status',
                  render: (r) => <StatusBadge status={r.status} />,
                },
              ]}
            />
          )}
        </Card>

        {/* Right 11-Tab Investigation Dossier */}
        <Card className="lg:col-span-8">
          {!inc ? (
            <EmptyState
              title="No Incident Selected"
              description="Select an incident from the queue or run offline replay / NetFlow / threat correlation."
            />
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 pb-3 border-b border-slate-200">
                <div>
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="font-mono text-sm font-semibold text-slate-900">{inc.id}</span>
                    <SeverityBadge severity={inc.severity} />
                    <StatusBadge status={inc.status} />
                    <Badge tone="neutral">{inc.incident_type}</Badge>
                  </div>
                  <h2 className="text-base font-semibold text-slate-900 mt-1">{inc.title}</h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Target <span className="font-mono text-slate-800">{inc.target_ip || inc.source_ip || 'N/A'}</span> • Stage{' '}
                    <span className="font-mono">{inc.predicted_stage}</span> • Risk{' '}
                    <strong className="tabular-nums">{Number(inc.risk_score || 0).toFixed(3)}</strong> • Created{' '}
                    {formatTimestamp(inc.created_at)}
                  </p>
                </div>

                {/* Safe Dossier Exports */}
                <div className="flex items-center gap-1.5 flex-wrap">
                  {['json', 'csv', 'md', 'pdf'].map((fmt) => (
                    <a
                      key={fmt}
                      href={exportUrl(fmt)}
                      className="px-2.5 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-medium text-slate-700 inline-flex items-center gap-1"
                    >
                      <Download size={11} /> {fmt.toUpperCase()}
                    </a>
                  ))}
                </div>
              </div>

              {/* All 11 Required Investigation Tabs */}
              <div className="overflow-x-auto pb-1">
                <Tabs
                  activeTab={activeTab}
                  onChange={setActiveTab}
                  tabs={DETAIL_TABS.map((t) => ({
                    id: t.id,
                    label: t.label,
                    badge: t.id === 'overview' ? undefined : tabCounts[t.id],
                  }))}
                />
              </div>

              {detailLoading ? (
                <SkeletonTable rows={4} />
              ) : (
                <div className="text-xs space-y-3">
                  {activeTab === 'overview' && (
                    <div className="space-y-3">
                      <NoticeBanner tone="blue" icon={Lock} title="Isolated Simulation & Honest Outcome Boundary">
                        CyberHeal operates exclusively with <code>SAFE_MODE=True</code>. Simulated actions update only the virtual control plane state and never modify host OS firewalls or historical replay packets.
                      </NoticeBanner>
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                          <div className="text-[11px] text-slate-500">Evidence Items</div>
                          <div className="text-sm font-semibold text-slate-900 tabular-nums mt-0.5">{evidence.length}</div>
                        </div>
                        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                          <div className="text-[11px] text-slate-500">Agent Steps Run</div>
                          <div className="text-sm font-semibold text-slate-900 tabular-nums mt-0.5">{agentExecs.length || inc.logs?.length || 0}</div>
                        </div>
                        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                          <div className="text-[11px] text-slate-500">Guardian Evaluations</div>
                          <div className="text-sm font-semibold text-slate-900 tabular-nums mt-0.5">{guardianDecs.length}</div>
                        </div>
                        <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                          <div className="text-[11px] text-slate-500">Audit Events (Chained)</div>
                          <div className="text-sm font-semibold text-slate-900 tabular-nums mt-0.5">{auditEvents.length}</div>
                        </div>
                      </div>
                      <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1.5">
                        <div className="font-semibold text-slate-800">Incident Description & Metadata</div>
                        <p className="text-slate-600">{inc.description || inc.evidence_summary?.description || 'No description recorded.'}</p>
                        <pre className="p-2 rounded bg-white border border-slate-200 font-mono text-[11px] overflow-x-auto">
                          {JSON.stringify(inc.metadata || inc.evidence_summary?.metadata || {}, null, 2)}
                        </pre>
                      </div>
                    </div>
                  )}

                  {activeTab === 'timeline' && (
                    <div className="space-y-2 max-h-96 overflow-y-auto">
                      {agentExecs.length > 0 ? (
                        agentExecs.map((ae, i) => (
                          <div key={ae.execution_id || ae.id || `aex-${i}`} className="p-2.5 rounded-lg border border-slate-200 bg-white flex items-center justify-between gap-3">
                            <div>
                              <div className="flex items-center gap-2">
                                <Badge tone="blue">{ae.agent_id || ae.agent_name}</Badge>
                                <StatusBadge status={ae.status} />
                                <span className="font-mono text-[11px] text-slate-700">Step #{ae.step_order ?? ''} {ae.decision_reason || ae.step_name || ''}</span>
                              </div>
                              {(ae.error_info || ae.error_message) && <div className="text-red-600 mt-1">{ae.error_info || ae.error_message}</div>}
                            </div>
                            <div className="text-right shrink-0">
                              <div className="font-mono font-semibold text-slate-900 tabular-nums">{Number(ae.duration_ms || 0).toFixed(2)} ms</div>
                              <div className="text-[10px] text-slate-400">{formatTimestamp(ae.started_ts)}</div>
                            </div>
                          </div>
                        ))
                      ) : (inc.logs || []).length > 0 ? (
                        inc.logs.map((l, idx) => (
                          <div key={idx} className="p-2 rounded-lg border border-slate-200 bg-slate-50 flex justify-between gap-2">
                            <span><strong className="text-blue-700">[{l.agent}]</strong> {l.message}</span>
                            <span className="text-slate-400 font-mono shrink-0">{formatTimestamp(l.timestamp)}</span>
                          </div>
                        ))
                      ) : (
                        <EmptyState title="No Agent Timeline Events Yet" description="Agent steps are recorded automatically during CyberHeal runs." />
                      )}
                    </div>
                  )}

                  {activeTab === 'evidence' && (
                    <div className="space-y-2 max-h-96 overflow-y-auto">
                      {evidence.length === 0 ? (
                        <EmptyState title="No Structured Evidence Items" description="Correlate telemetry or run workflow agents to capture provenance records." />
                      ) : (
                        evidence.map((ev, i) => (
                          <div key={ev.evidence_id || `ev-${i}`} className="p-3 rounded-lg border border-slate-200 bg-slate-50 space-y-1">
                            <div className="flex items-center justify-between gap-2 flex-wrap">
                              <div className="flex items-center gap-1.5">
                                <Badge tone="blue">{ev.evidence_type}</Badge>
                                <Badge tone={ev.polarity === 'CONFLICTING' ? 'red' : 'emerald'}>{ev.polarity}</Badge>
                                <Badge tone="neutral">{ev.evidence_class}</Badge>
                              </div>
                              <span className="font-mono text-[11px] text-slate-500">Source: {ev.source}</span>
                            </div>
                            <pre className="p-2 rounded bg-white border border-slate-200 font-mono text-[11px] overflow-x-auto">
                              {JSON.stringify(parseJsonSafe(ev.evidence_value_json ?? ev.value_json, ev.evidence_value_json ?? ev.value_json), null, 2)}
                            </pre>
                          </div>
                        ))
                      )}
                    </div>
                  )}

                  {activeTab === 'rca' && (
                    <div className="space-y-2.5">
                      {(inc.root_causes || []).length === 0 ? (
                        <EmptyState title="No Root Cause Hypothesis Recorded" description="CausorAgent synthesizes supporting, conflicting, and missing evidence during pipeline execution." />
                      ) : (
                        inc.root_causes.map((rc, i) => (
                          <div key={i} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-2">
                            <div className="flex items-center justify-between flex-wrap gap-2">
                              <span className="font-semibold text-slate-900">{rc.diagnosis_status || 'RCA_HYPOTHESIS'}</span>
                              <Badge tone="blue">Confidence: {(Number(rc.confidence || 0) * 100).toFixed(0)}%</Badge>
                            </div>
                            <p className="text-slate-700">{rc.description}</p>
                            {rc.mitre_mapping && (
                              <div className="font-mono text-[11px] text-indigo-700">MITRE Context: {rc.mitre_mapping}</div>
                            )}
                            <div className="grid grid-cols-1 md:grid-cols-3 gap-2">
                              <div className="p-2 rounded bg-white border border-emerald-200">
                                <div className="font-semibold text-emerald-700 mb-1">Supporting ({(rc.supporting_evidence || []).length})</div>
                                {(rc.supporting_evidence || []).map((s, j) => <div key={j}>• {s}</div>)}
                              </div>
                              <div className="p-2 rounded bg-white border border-red-200">
                                <div className="font-semibold text-red-700 mb-1">Conflicting ({(rc.conflicting_evidence || []).length})</div>
                                {(rc.conflicting_evidence || []).map((s, j) => <div key={j}>• {s}</div>)}
                              </div>
                              <div className="p-2 rounded bg-white border border-amber-200">
                                <div className="font-semibold text-amber-800 mb-1">Missing ({(rc.missing_evidence || []).length})</div>
                                {(rc.missing_evidence || []).map((s, j) => <div key={j}>• {s}</div>)}
                              </div>
                            </div>
                            {rc.limitations && <div className="text-[11px] text-slate-500">Scope Note: {rc.limitations}</div>}
                          </div>
                        ))
                      )}
                    </div>
                  )}

                  {activeTab === 'proposal' && (
                    <div className="space-y-2.5">
                      {proposals.length === 0 ? (
                        <EmptyState title="No Typed Proposals Saved" description="PlannerAgent generates reversible SAFE_MODE proposals with SHA-256 plan hashes." />
                      ) : (
                        proposals.map((p, i) => {
                          const plan = parseJsonSafe(p.proposal_json, {});
                          const rejectedAlts = parseJsonSafe(p.rejected_alternatives_json, null) || plan.rejected_alternatives || [];
                          return (
                            <div key={p.proposal_id || `prop-${i}`} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-2">
                              <div className="flex items-center justify-between flex-wrap gap-2">
                                <span className="font-mono font-semibold text-slate-900">{p.proposal_id}</span>
                                <div className="flex items-center gap-1.5">
                                  <Badge tone="blue">{p.action_type}</Badge>
                                  <StatusBadge status={p.proposal_status} />
                                </div>
                              </div>
                              <div className="font-mono text-[11px] text-slate-600 break-all">Hash: {p.proposal_hash}</div>
                              <div className="text-slate-700">{p.selection_rationale || p.objective || plan.selection_rationale || plan.objective}</div>
                              {rejectedAlts.length > 0 && (
                                <div className="p-2 rounded bg-white border border-slate-200">
                                  <div className="font-semibold text-slate-700 mb-1">Rejected Alternatives</div>
                                  {rejectedAlts.map((ra, idx) => (
                                    <div key={idx} className="text-[11px] text-slate-600">• {ra.action || ra.option || 'Option'}: {ra.reason || JSON.stringify(ra)}</div>
                                  ))}
                                </div>
                              )}
                            </div>
                          );
                        })
                      )}
                    </div>
                  )}

                  {activeTab === 'guardian' && (
                    <div className="space-y-2.5">
                      {guardianDecs.length === 0 ? (
                        <EmptyState title="No Guardian Decision Records" description="GuardianSafetyEngine evaluates all 18 policy & blast-radius checks before approval/execution." />
                      ) : (
                        guardianDecs.map((gd, i) => {
                          const checks = parseJsonSafe(gd.check_results_json || gd.policy_checks_json, {});
                          const blast = gd.blast_radius_json
                            ? parseJsonSafe(gd.blast_radius_json, {})
                            : (checks?.blast_radius || {
                                protected_asset_status: gd.protected_asset_status,
                                safety_evaluation: gd.safety_evaluation,
                              });
                          const blockReasons = parseJsonSafe(gd.blocking_reasons_json, []);
                          return (
                            <div key={gd.decision_id || `gdec-${i}`} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-2">
                              <div className="flex items-center justify-between gap-2 flex-wrap">
                                <span className="font-mono font-semibold text-slate-900">{gd.decision_id}</span>
                                <div className="flex items-center gap-1.5">
                                  <Badge tone="neutral">Policy v{gd.policy_version}</Badge>
                                  <StatusBadge status={gd.final_decision} />
                                </div>
                              </div>
                              <div className="text-slate-700">{gd.blocking_reason || (blockReasons.length ? blockReasons.join('; ') : gd.explanation)}</div>
                              <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                                <pre className="p-2 rounded bg-white border border-slate-200 font-mono text-[10px] overflow-x-auto max-h-48">
                                  {JSON.stringify(checks, null, 2)}
                                </pre>
                                <pre className="p-2 rounded bg-white border border-slate-200 font-mono text-[10px] overflow-x-auto max-h-48">
                                  {JSON.stringify(blast, null, 2)}
                                </pre>
                              </div>
                            </div>
                          );
                        })
                      )}
                    </div>
                  )}

                  {activeTab === 'approvals' && (
                    <div className="space-y-2.5">
                      {approvals.length === 0 ? (
                        <EmptyState title="No Human Approval Requests" description="Approvals are created when Guardian returns REQUIRE_HUMAN_APPROVAL." />
                      ) : (
                        approvals.map((ap, i) => (
                          <div key={ap.approval_id || ap.id || `ap-${i}`} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
                            <div className="flex items-center justify-between flex-wrap gap-2">
                              <span className="font-mono font-semibold text-slate-900">{ap.approval_id || ap.id}</span>
                              <StatusBadge status={ap.authorization_status || ap.status || ap.decision} />
                            </div>
                            <div className="font-mono text-[11px] text-slate-500 break-all">Plan Hash: {ap.proposal_hash || ap.plan_hash}</div>
                            <div className="text-slate-700">
                              Decided By: <strong>{ap.authorized_actor || ap.decided_by || 'Pending'}</strong> • Reason: {ap.decision_reason || 'N/A'}
                            </div>
                            {ap.status === 'PENDING' && (
                              <Button size="sm" onClick={() => onNavigate('human_approvals')}>
                                Open in Human Approvals Queue
                              </Button>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  )}

                  {activeTab === 'execution' && (
                    <div className="space-y-2.5">
                      {executions.length === 0 ? (
                        <EmptyState title="No Simulation Executions Recorded" description="Executions only run inside SafeSimulationEnvironment after Guardian & Approval gates clear." />
                      ) : (
                        executions.map((ex, i) => (
                          <div key={ex.execution_id || `ex-${i}`} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-2">
                            <div className="flex items-center justify-between flex-wrap gap-2">
                              <span className="font-mono font-semibold text-slate-900">{ex.execution_id}</span>
                              <div className="flex items-center gap-1.5">
                                <Badge tone={String(ex.execution_id || '').startsWith('LABEXEC-') ? 'amber' : 'neutral'}>
                                  {String(ex.execution_id || '').startsWith('LABEXEC-') ? 'Isolated Lab (127.0.0.1)' : 'Simulation'}
                                </Badge>
                                <Badge tone="blue">{ex.simulated_action || ex.action_type}</Badge>
                                <StatusBadge status={ex.simulation_status} />
                                {ex.rolled_back ? <StatusBadge status="ROLLED_BACK_SIMULATED" /> : null}
                              </div>
                            </div>
                            <div className="font-mono text-[11px] text-slate-500">Idempotency: {ex.idempotency_key}</div>
                            {ex.execution_outcome && <div className="text-slate-700">{ex.execution_outcome}</div>}
                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                              <pre className="p-2 rounded bg-white border border-slate-200 font-mono text-[10px] overflow-x-auto">
                                BEFORE: {JSON.stringify(parseJsonSafe(ex.state_before_json, {}), null, 2)}
                              </pre>
                              <pre className="p-2 rounded bg-white border border-slate-200 font-mono text-[10px] overflow-x-auto">
                                AFTER: {JSON.stringify(parseJsonSafe(ex.state_after_json, {}), null, 2)}
                              </pre>
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  )}

                  {activeTab === 'verification' && (
                    <div className="space-y-3">
                      <NoticeBanner tone="amber" icon={AlertTriangle} title="Historical vs Simulation Boundary">
                        Simulation verification compares isolated virtual control-plane state and simulation metrics. Historical replay traffic is immutable and is NEVER claimed to be altered by simulation.
                      </NoticeBanner>
                      {executions.length > 0 && (
                        <div className="flex justify-end">
                          <Button variant="secondary" size="sm" disabled={rollbackBusy} onClick={handleSimulatedRollback}>
                            <RotateCcw size={13} /> {rollbackBusy ? 'Rolling Back Simulation...' : 'Execute Simulated Rollback'}
                          </Button>
                        </div>
                      )}
                      {verifications.length === 0 ? (
                        <EmptyState title="No Verification Records Yet" description="VerifierAgent evaluates TRR, residual risk, and simulation boundaries after execution." />
                      ) : (
                        verifications.map((ver, i) => (
                          <div key={ver.verification_id || `ver-${i}`} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
                            <div className="flex items-center justify-between flex-wrap gap-2">
                              <span className="font-mono font-semibold text-slate-900">{ver.verification_id}</span>
                              <StatusBadge status={ver.verification_status} />
                            </div>
                            <div className="text-slate-700">
                              TRR: <strong className="tabular-nums">{(Number(ver.threat_reduction_ratio || 0) * 100).toFixed(1)}%</strong> • Residual Risk:{' '}
                              <strong className="tabular-nums">{Number(ver.residual_risk || 0).toFixed(3)}</strong>
                            </div>
                            {ver.remaining_uncertainty && <div className="text-slate-600">{ver.remaining_uncertainty}</div>}
                          </div>
                        ))
                      )}
                    </div>
                  )}

                  {activeTab === 'rlm' && (
                    <div className="space-y-2.5">
                      <NoticeBanner tone="blue" icon={ShieldCheck} title="Offline RLM Governance Only">
                        Reflective learning captures structured feedback and research recommendations ONLY. Autonomous weight mutation or model promotion is strictly disabled.
                      </NoticeBanner>
                      {rlmRecords.length === 0 ? (
                        <EmptyState title="No RLM Records for Incident" description="ReflectiveLearningAgent records appear after workflow verification or rejection." />
                      ) : (
                        rlmRecords.map((r) => (
                          <div key={r.record_id} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-2">
                            <div className="flex items-center justify-between gap-2 flex-wrap">
                              <span className="font-mono font-semibold text-slate-900">{r.record_id}</span>
                              <StatusBadge status={r.review_status} />
                            </div>
                            <div className="text-slate-700">
                              {r.suggested_improvement || r.summary || 'Offline RLM feedback captured'}
                              {r.identified_weakness ? ` • Weakness: ${r.identified_weakness}` : ''}
                            </div>
                            <div className="flex items-center gap-2 pt-1">
                              <Button
                                size="sm"
                                variant="secondary"
                                disabled={rlmBusyId === r.record_id}
                                onClick={() => handleRlmReview(r.record_id, 'ACCEPTED_FOR_RESEARCH')}
                              >
                                Accept for Research
                              </Button>
                              <Button
                                size="sm"
                                variant="ghost"
                                disabled={rlmBusyId === r.record_id}
                                onClick={() => handleRlmReview(r.record_id, 'REJECTED')}
                              >
                                Reject RLM Suggestion
                              </Button>
                            </div>
                          </div>
                        ))
                      )}
                      {similarData && (
                        <div className="pt-2 space-y-2">
                          <div className="font-semibold text-slate-800 text-xs">
                            Retrieved Similar Historical Incidents ({(similarData.matches || []).length} • {similarData.target_environment} • {similarData.retrieval_metadata?.latency_ms ?? 0} ms)
                          </div>
                          {(similarData.matches || []).length === 0 ? (
                            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 text-slate-500">
                              No compatible prior historical experiences matched within {similarData.target_environment}.
                            </div>
                          ) : (
                            (similarData.matches || []).map((m) => (
                              <div key={m.experience_id} className="p-2.5 rounded-lg bg-blue-50/40 border border-blue-200 space-y-1">
                                <div className="flex items-center justify-between gap-2">
                                  <span className="font-mono font-semibold text-blue-900">{m.incident_id} ({m.attack_stage})</span>
                                  <Badge tone="blue">Sim {(Number(m.similarity_score) * 100).toFixed(1)}%</Badge>
                                </div>
                                <div className="text-slate-700">
                                  Action: <span className="font-mono">{m.proposed_response}</span> • Outcome: <strong>{m.response_outcome}</strong> • Verification: <strong>{m.verification_status}</strong> • TRR {(Number(m.threat_reduction_ratio) * 100).toFixed(0)}%
                                </div>
                                <div className="text-[11px] text-slate-500">{m.advisory_note}</div>
                              </div>
                            ))
                          )}
                        </div>
                      )}
                    </div>
                  )}

                  {activeTab === 'audit' && (
                    <div className="space-y-2 max-h-96 overflow-y-auto">
                      {auditEvents.length === 0 ? (
                        <EmptyState title="No SQLite Chained Audit Events" description="All state transitions, approvals, simulations, and rollbacks append SHA-256 hash-linked rows." />
                      ) : (
                        auditEvents.map((ae, i) => (
                          <div key={ae.event_id || ae.id || `aud-${i}`} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 space-y-1">
                            <div className="flex items-center justify-between gap-2">
                              <div className="flex items-center gap-2">
                                <Badge tone="indigo">#{ae.seq ?? ae.seq_num ?? 0}</Badge>
                                <span className="font-mono font-semibold text-slate-900">{ae.event_category || ae.event_type || ae.action}</span>
                                <span className="text-slate-500">by {ae.actor_or_component || ae.actor}</span>
                              </div>
                              <span className="text-[11px] text-slate-400">{formatTimestamp(ae.event_ts || ae.timestamp)}</span>
                            </div>
                            <div className="font-mono text-[10px] text-slate-500 truncate">
                              prev: {ae.prev_event_hash || ae.prev_hash} → hash: {ae.event_hash}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
