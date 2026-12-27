import React, { useCallback, useEffect, useState } from 'react';
import { Lock, RefreshCw, ShieldAlert, ShieldCheck, CheckCircle2 } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  KpiCard,
  NoticeBanner,
  SkeletonTable,
  StatusBadge,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { ShadowSafetyControlsCard } from '../components/ShadowIntelligencePanels';
import { apiFetch, formatTimestamp } from '../utils/api';

const parseSafe = (val) => {
  if (!val) return {};
  if (typeof val === 'string') {
    try { return JSON.parse(val); } catch { return {}; }
  }
  return val;
};

export default function GuardianSafetyPage({ onNavigate, refreshSignal }) {
  const [data, setData] = useState(null);
  const [auditInfo, setAuditInfo] = useState(null);
  const [labStatus, setLabStatus] = useState(null);
  const [rlmIntel, setRlmIntel] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadGuardian = useCallback(async () => {
    try {
      const [gRes, aRes, lRes, rRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/guardian'),
        apiFetch('/api/v1/audit/verify').catch(() => null),
        apiFetch('/api/v1/lab/status').catch(() => null),
        apiFetch('/api/v1/rlm/intelligence').catch(() => null),
      ]);
      setData(gRes);
      setAuditInfo(aRes);
      setLabStatus(lRes);
      setRlmIntel(rRes);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadGuardian();
  }, [loadGuardian, refreshSignal]);

  const rules = data?.policy_rules || [];
  const assets = data?.protected_assets || [];
  const persisted = data?.persisted_guardian_evaluations || [];
  const containment = data?.phase342_containment_audit || [];

  const blockedCount = persisted.filter((d) => String(d.final_decision || '').includes('BLOCK') || String(d.final_decision || '').includes('INSUFFICIENT') || String(d.final_decision || '').includes('UNKNOWN') || String(d.final_decision || '').includes('PROTECTED') || String(d.final_decision || '').includes('INVALID') || String(d.final_decision || '').includes('EXPIRED')).length;
  const approvedCount = persisted.length - blockedCount;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Guardian & Safety</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Authoritative {data?.total_checks_enforced ?? 18}-check Guardian policy engine (v{data?.policy_version || '4.2.0'}), protected assets, blast-radius assessments, and audit chain integrity.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadGuardian}>
          <RefreshCw size={13} /> Refresh Policies
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadGuardian} />

      <NoticeBanner tone="emerald" icon={Lock} title="SAFE_MODE=True Authoritative Non-Bypassable Enforcement">
        Guardian policy v{data?.policy_version || '4.2.0'} cannot be bypassed by CommanderAgent, PlannerAgent, ExecutorAgent, or Human Approvals. Unknown safety or unknown target criticality strictly prohibits disruptive simulation.
      </NoticeBanner>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Safety Policy Version" value={`v${data?.policy_version || '4.2.0'}`} subtext={`${data?.total_checks_enforced ?? 18} checks enforced`} icon={ShieldCheck} tone="emerald" />
        <KpiCard label="Guardian Evaluations" value={persisted.length} subtext={`${approvedCount} passed / ${blockedCount} blocked`} icon={CheckCircle2} tone="blue" />
        <KpiCard label="Protected Assets" value={assets.length} subtext="Critical infrastructure inventory" icon={Lock} tone="amber" />
        <KpiCard
          label="Audit Hash Chain"
          value={auditInfo ? (auditInfo.overall_valid ? 'VERIFIED' : 'ANOMALY') : 'N/A'}
          subtext={`${auditInfo?.sqlite_audit_chain?.total_events ?? 0} chained SQLite events`}
          icon={ShieldAlert}
          tone={auditInfo?.overall_valid ? 'emerald' : 'red'}
        />
      </div>

      {/* Policy Rules */}
      <Card>
        <CardHeader title="Enforced Guardian Safety Rules" subtitle="Deterministic pre-execution and pre-approval controls" icon={ShieldCheck} />
        {loading && !data ? (
          <SkeletonTable rows={5} />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {rules.map((r) => (
              <div key={r.rule_id} className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-blue-700">{r.rule_id}</span>
                  <StatusBadge status={r.status} />
                </div>
                <div className="text-xs font-semibold text-slate-900 mt-1">{r.name}</div>
                <div className="text-xs text-slate-600 mt-1 leading-relaxed">{r.description}</div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Persisted Guardian Evaluations */}
      <Card>
        <CardHeader title={`Persisted Guardian Evaluations & Blast-Radius Assessments (${persisted.length})`} subtitle="Every proposal checked for target validity, critical protection, evidence freshness, conflicts, hash & blast radius" />
        {persisted.length === 0 ? (
          <EmptyState title="No Guardian Evaluations Saved Yet" description="Guardian evaluations appear whenever CyberHeal processes an incident." />
        ) : (
          <DataTable
            rows={persisted}
            rowKey={(r) => r.decision_id}
            pageSize={8}
            searchPlaceholder="Search incident, action, target, decision..."
            columns={[
              {
                key: 'incident_id',
                label: 'Incident',
                render: (r) => (
                  <button
                    type="button"
                    onClick={() => onNavigate('incident_management', { incidentId: r.incident_id })}
                    className="font-mono text-blue-600 hover:underline font-medium"
                  >
                    {r.incident_id}
                  </button>
                ),
              },
              { key: 'proposal_id', label: 'Proposal', render: (r) => <Badge tone="blue">{r.proposal_id || 'PROPOSAL'}</Badge> },
              { key: 'safety_evaluation', label: 'Safety Class', render: (r) => <span className="font-mono">{r.safety_evaluation || 'N/A'}</span> },
              { key: 'final_decision', label: 'Decision', render: (r) => <StatusBadge status={r.final_decision} /> },
              {
                key: 'protected_asset_status',
                label: 'Blast Radius / Asset',
                render: (r) => {
                  const chk = parseSafe(r.check_results_json);
                  const br = r.blast_radius_json ? parseSafe(r.blast_radius_json) : (chk?.blast_radius || {});
                  return (
                    <span className="text-[11px] text-slate-700">
                      {r.protected_asset_status || 'N/A'} • BR={br.estimated_severity || chk?.blast_radius?.estimated_severity || 'LOW'} ({Object.keys(chk).length} checks)
                    </span>
                  );
                },
              },
              {
                key: 'blocking_reason',
                label: 'Reason / Outcome',
                render: (r) => <span className="text-[11px] text-slate-600">{r.blocking_reason || r.explanation}</span>,
              },
              { key: 'evaluated_ts', label: 'Evaluated', render: (r) => <span>{formatTimestamp(r.evaluated_ts)}</span> },
            ]}
          />
        )}
      </Card>

      {/* Protected Assets & Containment */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader title={`Protected Asset Context Store (${assets.length})`} icon={ShieldAlert} />
          <DataTable
            rows={assets}
            rowKey={(r, i) => r.ip_address || r.ip || r.hostname || i}
            pageSize={6}
            columns={[
              { key: 'ip_address', label: 'IP Address', render: (r) => <span className="font-mono font-medium">{r.ip_address || r.ip || 'N/A'}</span> },
              { key: 'hostname', label: 'Hostname' },
              { key: 'criticality', label: 'Criticality', render: (r) => <StatusBadge status={r.criticality} /> },
              {
                key: 'is_critical_infrastructure',
                label: 'Infra',
                render: (r) => (r.is_critical_infrastructure ? <Badge tone="red">CRITICAL</Badge> : <Badge tone="neutral">Standard</Badge>),
              },
            ]}
          />
        </Card>

        <Card>
          <CardHeader title="Phase 3.4.2 Containment Audit Benchmark" subtitle="103 sporadic benign escalations reduced to 0" />
          <DataTable
            rows={containment}
            rowKey={(r, i) => `${r.Host_IP}-${i}`}
            pageSize={6}
            columns={[
              { key: 'Host_IP', label: 'Host', render: (r) => <span className="font-mono">{r.Host_IP}</span> },
              { key: 'Host_Type', label: 'Ground Truth' },
              { key: 'Unpatched_Escalation_Tier', label: 'Before' },
              { key: 'Patched_Escalation_Tier', label: 'After', render: (r) => <StatusBadge status={r.Patched_Escalation_Tier === 'OBSERVATION_ONLY' ? 'RESOLVED' : 'ACTIVE'} /> },
            ]}
          />
        </Card>
      </div>

      <ShadowSafetyControlsCard refreshSignal={refreshSignal} />

      <Card>
        <CardHeader
          title="Isolated Cybersecurity Laboratory & Host Virtualization Boundary"
          subtitle="Read-only host capability audit and target allowlist (SAFE_MODE=True on host & production)"
          icon={Lock}
        />
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Lab Tier</div>
            <div className="font-mono font-semibold text-slate-900 mt-0.5">{labStatus?.host_isolation_audit?.selected_lab_tier || 'USER_SPACE_LOOPBACK_127_0_0_1'}</div>
          </div>
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">OS / Kernel VM Isolation</div>
            <div className="font-mono font-semibold text-slate-900 mt-0.5">{labStatus?.host_isolation_audit?.os_kernel_isolation_available ? 'AVAILABLE' : 'NOT_INSTALLED (No Admin)'}</div>
          </div>
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Host Firewall Changes</div>
            <div className="font-mono font-semibold text-emerald-700 mt-0.5">{labStatus?.host_isolation_audit?.host_firewall_touched ? 'YES' : '0 (Forbidden)'}</div>
          </div>
          <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <div className="text-slate-500">Active Disposable Labs</div>
            <div className="font-mono font-semibold text-slate-900 mt-0.5">{(labStatus?.active_labs || []).length}</div>
          </div>
        </div>
      </Card>

      {rlmIntel && (
        <Card>
          <CardHeader
            title="Learning Quality & Autonomous Mutation Governance"
            subtitle={rlmIntel.provenance_governance || 'Guardian safety engine remains independent of RLM'}
            icon={ShieldCheck}
          />
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Eligible Experiences</div>
              <div className="font-mono font-semibold text-slate-900 mt-0.5">{rlmIntel.eligible_experiences}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-amber-50/50 border border-amber-200">
              <div className="text-slate-500">Rejected / Ineligible Records</div>
              <div className="font-mono font-semibold text-amber-800 mt-0.5">{rlmIntel.rejected_experiences_count}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Pending Advisory Reviews</div>
              <div className="font-mono font-semibold text-slate-900 mt-0.5">{rlmIntel.recommendation_status_counts?.PENDING_REVIEW ?? 0}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-emerald-50/50 border border-emerald-200">
              <div className="text-slate-500">Autonomous Policy Mutation</div>
              <div className="font-mono font-semibold text-emerald-700 mt-0.5">FORBIDDEN</div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
