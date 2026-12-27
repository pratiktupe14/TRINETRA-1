import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Lock,
  RefreshCw,
  ShieldAlert,
  UserCheck,
  XCircle,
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
  SkeletonTable,
  StatusBadge,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { apiFetch, formatTimestamp } from '../utils/api';
import { useOperatorAuth } from '../context/OperatorAuthContext';

export default function HumanApprovalsPage({ onNavigate, refreshSignal, onApprovalChanged }) {
  const { verified: operatorAuthed, setModalOpen: openAuthModal } = useOperatorAuth();
  const [data, setData] = useState(null);
  const [rlmIntel, setRlmIntel] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [operatorId, setOperatorId] = useState('SOC_Operator_1');
  const [note, setNote] = useState('Verified isolated SAFE_MODE simulation via TRINETRA console');
  const [rejectReason, setRejectReason] = useState('');
  const [banner, setBanner] = useState(null);
  const [error, setError] = useState(null);

  const loadApprovals = useCallback(async () => {
    try {
      const [res, rlmRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/approvals'),
        apiFetch('/api/v1/rlm/intelligence').catch(() => null),
      ]);
      setData(res);
      if (rlmRes) setRlmIntel(rlmRes);
      if (!selectedId && (res.pending || []).length > 0) {
        setSelectedId(res.pending[0].id);
      }
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    loadApprovals();
  }, [loadApprovals, refreshSignal]);

  const pending = data?.pending || [];
  const history = data?.history || [];
  const selected = pending.find((a) => a.id === selectedId) || pending[0] || null;
  const guardianBlocked = Boolean(
    selected?.guardian_assessment &&
    (selected.guardian_assessment.approved_for_pipeline === false || selected.guardian_assessment.approved === false)
  );
  const approvalDisabled = !selected || busy || selected.is_expired || guardianBlocked;

  const handleAuthorizeAndSimulate = async (app) => {
    setBusy(true);
    setBanner(null);
    try {
      const res = await apiFetch(`/api/v1/approvals/${encodeURIComponent(app.id)}/execute`, {
        method: 'POST',
        body: JSON.stringify({
          operator_id: operatorId.trim() || 'SOC_Operator_1',
          submitted_plan_hash: app.plan_hash,
          note: note.trim() || 'Authorized simulation in SAFE_MODE=True',
        }),
      });
      setBanner({
        tone: 'emerald',
        text: `Approval ${app.id} authorized & simulated safely (Incident ${app.incident_id} -> ${res.status}; zero OS/firewall changes).`,
      });
      setSelectedId(null);
      await loadApprovals();
      if (onApprovalChanged) await onApprovalChanged();
    } catch (err) {
      setBanner({ tone: 'red', text: `Authorization refused: ${err.message || err}` });
    } finally {
      setBusy(false);
    }
  };

  const handleReject = async (app) => {
    if (!rejectReason.trim()) {
      setBanner({ tone: 'amber', text: 'A mandatory justification reason is required to reject an approval request.' });
      return;
    }
    setBusy(true);
    setBanner(null);
    try {
      await apiFetch(`/api/v1/approvals/${encodeURIComponent(app.id)}/reject`, {
        method: 'POST',
        body: JSON.stringify({
          operator_id: operatorId.trim() || 'SOC_Operator_1',
          reason: rejectReason.trim(),
        }),
      });
      setBanner({ tone: 'amber', text: `Approval ${app.id} rejected and recorded for offline RLM review.` });
      setRejectReason('');
      setSelectedId(null);
      await loadApprovals();
      if (onApprovalChanged) await onApprovalChanged();
    } catch (err) {
      setBanner({ tone: 'red', text: `Rejection failed: ${err.message || err}` });
    } finally {
      setBusy(false);
    }
  };

  const handleRevoke = async (app) => {
    setBusy(true);
    setBanner(null);
    try {
      await apiFetch(`/api/v1/approvals/${encodeURIComponent(app.id)}/revoke`, {
        method: 'POST',
        body: JSON.stringify({
          operator_id: operatorId.trim() || 'SOC_Operator_1',
          reason: rejectReason.trim() || 'Operator revoked authorization prior to execution',
        }),
      });
      setBanner({ tone: 'amber', text: `Approval ${app.id} explicitly revoked; stale execution permanently blocked.` });
      setRejectReason('');
      setSelectedId(null);
      await loadApprovals();
      if (onApprovalChanged) await onApprovalChanged();
    } catch (err) {
      setBanner({ tone: 'red', text: `Revocation failed: ${err.message || err}` });
    } finally {
      setBusy(false);
    }
  };

  const handleRecommendationDecision = async (recId, decision) => {
    setBusy(true);
    setBanner(null);
    try {
      await apiFetch(`/api/v1/rlm/recommendations/${encodeURIComponent(recId)}/decide`, {
        method: 'POST',
        body: JSON.stringify({
          operator_id: operatorId.trim() || 'SOC_Operator_1',
          decision,
          reason: rejectReason.trim() || `Advisory recommendation marked ${decision}`,
          reviewer_role: 'operator',
        }),
      });
      setBanner({ tone: 'blue', text: `Advisory recommendation ${recId} marked ${decision} (advisory context only; zero policy/model mutations).` });
      await loadApprovals();
    } catch (err) {
      setBanner({ tone: 'red', text: `Recommendation update failed: ${err.message || err}` });
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Human Approvals</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Cryptographically SHA-256 plan-hash bound SOC authorization queue for SAFE_MODE isolated simulation execution.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadApprovals}>
          <RefreshCw size={13} /> Refresh Queue
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadApprovals} />

      <NoticeBanner tone="blue" icon={Lock} title="Simulation-Only Authorization Governance">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span>
            Human approval authorizes <strong>SAFE_MODE=True isolated simulation ONLY</strong>. It binds strictly to canonical SHA-256 plan hashes, enforces expiry, and NEVER overrides Guardian policy vetoes or triggers OS firewall rules.
          </span>
          <Button variant={operatorAuthed ? 'secondary' : 'primary'} size="sm" onClick={() => openAuthModal(true)}>
            {operatorAuthed ? 'Operator Session Authorized' : 'Unlock Operator Token'}
          </Button>
        </div>
      </NoticeBanner>

      {banner && (
        <NoticeBanner tone={banner.tone} icon={banner.tone === 'emerald' ? CheckCircle2 : AlertTriangle} title="Approval Outcome">
          {banner.text}
        </NoticeBanner>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Pending Queue" value={pending.length} subtext="Awaiting operator signature" icon={UserCheck} tone={pending.length ? 'amber' : 'emerald'} />
        <KpiCard label="Decision History" value={history.length} subtext="Persisted SQLite audit log" icon={Lock} tone="blue" />
        <KpiCard label="Hash Binding" value="SHA-256" subtext="Anti-tamper plan verification" icon={ShieldAlert} tone="emerald" />
        <KpiCard label="Execution Target" value="Virtual Sandbox" subtext="Zero real OS side-effects" icon={CheckCircle2} tone="slate" />
      </div>

      {/* Split Panel: Queue + Decision Detail */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-5">
          <CardHeader title={`Pending Approvals (${pending.length})`} subtitle="Select request to inspect proposal & Guardian checks" icon={UserCheck} />
          {loading && !data ? (
            <SkeletonTable rows={4} />
          ) : pending.length === 0 ? (
            <EmptyState icon={UserCheck} title="Queue Clear" description="No pending simulation authorizations require operator input." />
          ) : (
            <div className="space-y-2">
              {pending.map((app) => {
                const active = selected?.id === app.id;
                return (
                  <button
                    key={app.id}
                    type="button"
                    onClick={() => setSelectedId(app.id)}
                    className={`w-full text-left p-3 rounded-xl border transition-colors ${
                      active ? 'border-blue-500 bg-blue-50/50' : 'border-slate-200 bg-white hover:bg-slate-50'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">{app.id}</span>
                      <StatusBadge status={app.is_expired ? 'EXPIRED' : app.status} />
                    </div>
                    <div className="text-xs text-slate-600 mt-1">
                      Incident <span className="font-mono">{app.incident_id}</span> • Target{' '}
                      <span className="font-mono">{app.target_ip}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5 tabular-nums">
                      Risk {Number(app.risk_score || 0).toFixed(3)} • Expires {formatTimestamp(app.expires_at)}
                    </div>
                  </button>
                );
              })}
            </div>
          )}
        </Card>

        <Card className="lg:col-span-7">
          <CardHeader title="Proposal & Guardian Cryptographic Review" subtitle="Approve or reject bound proposal version" />
          {!selected ? (
            <EmptyState title="No Pending Request Selected" description="Pending approval requests appear here with SHA-256 fingerprint, Guardian assessment, and rollback plan." />
          ) : (
            <div className="space-y-4 text-xs">
              <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5">
                <div className="flex items-center justify-between flex-wrap gap-2">
                  <span className="font-mono font-semibold text-slate-900">{selected.id}</span>
                  <div className="flex items-center gap-1.5">
                    <Badge tone="blue">Version v{selected.plan_version}</Badge>
                    <StatusBadge status={selected.is_expired ? 'EXPIRED' : selected.status} />
                  </div>
                </div>
                <div className="font-mono text-[11px] text-slate-600 break-all">Plan SHA-256: {selected.plan_hash}</div>
                <div className="text-slate-700">
                  Target: <strong className="font-mono">{selected.target_ip}</strong> • Stage:{' '}
                  <strong>{selected.predicted_stage}</strong> • Risk:{' '}
                  <strong className="tabular-nums">{Number(selected.risk_score || 0).toFixed(3)}</strong> • Expires:{' '}
                  <span className="font-mono">{formatTimestamp(selected.expires_at)}</span>
                </div>
                {selected.guardian_assessment?.blast_radius && (
                  <div className="text-[11px] text-slate-600">
                    Blast Radius:{' '}
                    <strong>{selected.guardian_assessment.blast_radius.estimated_severity || 'N/A'}</strong> • Scope:{' '}
                    <span className="font-mono">{selected.guardian_assessment.blast_radius.simulated_effect_scope || 'ISOLATED_SIMULATION_ONLY'}</span>
                  </div>
                )}
                {(selected.reasons || []).length > 0 && (
                  <div className="pt-1 text-slate-600">
                    Reasons: {(selected.reasons || []).join('; ')}
                  </div>
                )}
              </div>

              {(guardianBlocked || selected.is_expired) && (
                <NoticeBanner tone="red" icon={ShieldAlert} title="Authorization Blocked">
                  {selected.is_expired
                    ? 'This approval request has expired and cannot be executed.'
                    : 'Guardian policy vetoed this proposal; human approval is strictly disabled.'}
                </NoticeBanner>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <div className="font-semibold text-slate-700 mb-1">Proposed Simulated Action(s)</div>
                  <pre className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 font-mono text-[11px] overflow-x-auto">
                    {JSON.stringify(selected.proposed_actions || [], null, 2)}
                  </pre>
                </div>
                <div>
                  <div className="font-semibold text-slate-700 mb-1">Prepared Rollback Plan</div>
                  <pre className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 font-mono text-[11px] overflow-x-auto">
                    {JSON.stringify(selected.rollback_plan || [], null, 2)}
                  </pre>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-slate-100">
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Operator Identity</label>
                  <input
                    type="text"
                    value={operatorId}
                    onChange={(e) => setOperatorId(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200 font-mono"
                  />
                </div>
                <div>
                  <label className="block font-medium text-slate-700 mb-1">Approval Note / Ticket Ref</label>
                  <input
                    type="text"
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                    className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200"
                  />
                </div>
              </div>

              <div className="space-y-2">
                <input
                  type="text"
                  value={rejectReason}
                  onChange={(e) => setRejectReason(e.target.value)}
                  placeholder="Mandatory justification if rejecting proposal..."
                  className="w-full px-2.5 py-1.5 rounded-lg border border-slate-200"
                />
                <div className="flex flex-wrap items-center gap-2">
                  <Button variant="primary" size="sm" disabled={approvalDisabled} onClick={() => handleAuthorizeAndSimulate(selected)}>
                    <CheckCircle2 size={13} /> {busy ? 'Processing...' : 'Authorize & Run SAFE_MODE Simulation'}
                  </Button>
                  <Button variant="danger" size="sm" disabled={busy} onClick={() => handleReject(selected)}>
                    <XCircle size={13} /> Reject Proposal
                  </Button>
                  <Button variant="secondary" size="sm" disabled={busy} onClick={() => handleRevoke(selected)}>
                    Revoke Approval
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => onNavigate('incident_management', { incidentId: selected.incident_id })}>
                    Open Full Dossier
                  </Button>
                </div>
              </div>
            </div>
          )}
        </Card>
      </div>

      {/* Historical Log */}
      <Card>
        <CardHeader title={`Approval Decision History (${history.length})`} subtitle="Immutable audit trail bound to canonical SHA-256 plan hashes" />
        <DataTable
          rows={history}
          rowKey={(r) => r.id}
          pageSize={8}
          searchPlaceholder="Search approval ID, incident, operator, hash..."
          columns={[
            { key: 'id', label: 'Approval ID', render: (r) => <span className="font-mono font-medium">{r.id}</span> },
            {
              key: 'incident_id',
              label: 'Incident',
              render: (r) => (
                <button
                  type="button"
                  onClick={() => onNavigate('incident_management', { incidentId: r.incident_id })}
                  className="font-mono text-blue-600 hover:underline"
                >
                  {r.incident_id}
                </button>
              ),
            },
            { key: 'target_ip', label: 'Target', render: (r) => <span className="font-mono">{r.target_ip}</span> },
            { key: 'status', label: 'Decision', render: (r) => <StatusBadge status={r.status} /> },
            { key: 'decided_by', label: 'Operator', render: (r) => <span>{r.decided_by || 'System'}</span> },
            { key: 'plan_hash', label: 'Plan Hash', render: (r) => <span className="font-mono text-[11px]">{String(r.plan_hash || '').slice(0, 14)}...</span> },
            { key: 'decided_at', label: 'Decided', render: (r) => <span>{formatTimestamp(r.decided_at || r.created_at)}</span> },
          ]}
        />
      </Card>

      {/* Advisory Learning Recommendations Queue (Strictly Separated from Execution Approvals) */}
      <Card>
        <CardHeader
          title={`Advisory Learning Recommendations Review (${(rlmIntel?.recommendations || []).length})`}
          subtitle="SEPARATE GOVERNANCE GATE — Approving an advisory recommendation NEVER authorizes response execution or modifies models/Guardian policies"
          icon={ShieldAlert}
        />
        <div className="space-y-2.5 text-xs">
          {(rlmIntel?.recommendations || []).length === 0 ? (
            <EmptyState title="No Advisory Recommendations Pending" description="Recommendations appear once sufficient verified experience records accumulate." />
          ) : (
            (rlmIntel.recommendations || []).slice(0, 6).map((rec) => (
              <div key={rec.recommendation_id} className="p-3 rounded-xl border border-slate-200 bg-slate-50 space-y-1.5">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-semibold text-slate-900">{rec.recommendation_id} v{rec.version}</span>
                    <Badge tone="blue">{rec.category}</Badge>
                    <Badge tone="neutral">{rec.applicable_environment}</Badge>
                  </div>
                  <StatusBadge status={rec.status} />
                </div>
                <div className="font-semibold text-slate-900">{rec.title}</div>
                <div className="text-slate-700">{rec.proposed_improvement} • <span className="text-slate-500">{rec.uncertainty}</span></div>
                <div className="text-[11px] text-slate-500 font-mono">Refs: {(rec.supporting_experience_refs || []).join(', ') || 'None'} • Safety: Advisory Only</div>
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <Button size="sm" variant="secondary" disabled={busy || rec.status === 'EXPIRED' || rec.status === 'SUPERSEDED'} onClick={() => handleRecommendationDecision(rec.recommendation_id, 'APPROVED')}>
                    Approve Advisory
                  </Button>
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => handleRecommendationDecision(rec.recommendation_id, 'REJECTED')}>
                    Reject Advisory
                  </Button>
                  <Button size="sm" variant="ghost" disabled={busy} onClick={() => handleRecommendationDecision(rec.recommendation_id, 'WITHDRAWN')}>
                    Withdraw
                  </Button>
                </div>
              </div>
            ))
          )}
        </div>
      </Card>
    </div>
  );
}
