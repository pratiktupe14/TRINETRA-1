import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Lock,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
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

const parseSafe = (val) => {
  if (!val) return {};
  if (typeof val === 'string') {
    try { return JSON.parse(val); } catch { return {}; }
  }
  return val;
};

export default function ResponseVerificationPage({ onNavigate, refreshSignal }) {
  const [simData, setSimData] = useState(null);
  const [labStatus, setLabStatus] = useState(null);
  const [selectedExec, setSelectedExec] = useState(null);
  const [loading, setLoading] = useState(true);
  const [rollbackBusy, setRollbackBusy] = useState(false);
  const [banner, setBanner] = useState(null);
  const [error, setError] = useState(null);

  const loadSimulations = useCallback(async () => {
    try {
      const [res, labRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/simulations?limit=150'),
        apiFetch('/api/v1/lab/status').catch(() => null),
      ]);
      setSimData(res);
      setLabStatus(labRes);
      if (!selectedExec && (res.executions || []).length > 0) {
        setSelectedExec(res.executions[0]);
      }
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [selectedExec]);

  useEffect(() => {
    loadSimulations();
  }, [loadSimulations, refreshSignal]);

  const executions = simData?.executions || [];
  const verifications = simData?.verifications || [];

  const handleRollback = async (incId) => {
    if (!incId) return;
    setRollbackBusy(true);
    setBanner(null);
    try {
      const res = await apiFetch(`/api/v1/incidents/${encodeURIComponent(incId)}/rollback`, {
        method: 'POST',
        body: JSON.stringify({
          operator_id: 'SOC_Operator_Verification',
          reason: 'Operator triggered isolated simulation rollback verification',
          simulate_rollback_failure: false,
        }),
      });
      setBanner({
        tone: 'blue',
        text: `Simulated rollback completed for ${incId} -> status=${res.incident_status}.`,
      });
      await loadSimulations();
    } catch (err) {
      setBanner({ tone: 'red', text: `Rollback error: ${err.message || err}` });
    } finally {
      setRollbackBusy(false);
    }
  };

  const completedCount = executions.filter((e) => e.simulation_status === 'COMPLETED_SIMULATED').length;
  const labExecCount = executions.filter((e) => String(e.execution_id || '').startsWith('LABEXEC-') || String(e.simulation_status || '').includes('LAB_ISOLATED')).length;
  const failedCount = executions.filter((e) => String(e.simulation_status || '').includes('FAILED')).length;
  const rollbackCount = executions.filter((e) => e.rolled_back || String(e.simulation_status || '').includes('ROLLED_BACK')).length;
  const verifiedCount = verifications.filter((v) => v.verification_status === 'VERIFIED_SIMULATED' || v.verification_status === 'VERIFIED_LAB_ISOLATED').length;
  const labVerifiedCount = verifications.filter((v) => v.verification_status === 'VERIFIED_LAB_ISOLATED').length;
  const hostAudit = labStatus?.host_isolation_audit || {};

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Response & Verification</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Strict separation between SAFE_MODE virtual simulation and disposable 127.0.0.1 loopback laboratory execution, independent connectivity probing, and rollback receipts.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadSimulations}>
          <RefreshCw size={13} /> Refresh Simulations
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadSimulations} />

      <NoticeBanner tone="amber" icon={AlertTriangle} title="Strict Mode Separation (No Production Network Protection Claimed)">
        Simulations mutate virtual SQLite control planes only; Isolated Laboratory runs bind strictly to disposable <code>127.0.0.1</code> loopback proxies (<code>WSL2/Docker: {hostAudit.os_kernel_isolation_available ? 'Available' : 'Not Installed — User-Space Loopback'}</code>). Zero host OS firewall rules or external networks are touched (<code>SAFE_MODE=True</code>).
      </NoticeBanner>

      {banner && (
        <NoticeBanner tone={banner.tone} icon={CheckCircle2} title="Rollback Outcome">
          {banner.text}
        </NoticeBanner>
      )}

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Sim / Lab Executions" value={`${completedCount} / ${labExecCount}`} subtext={`${failedCount} failed • Sim vs 127.0.0.1 Lab`} icon={Activity} tone="blue" />
        <KpiCard label="Independent Verified" value={verifiedCount} subtext={`${labVerifiedCount} isolated-lab verified`} icon={ShieldCheck} tone="emerald" />
        <KpiCard label="Verified Rollbacks" value={rollbackCount} subtext="Virtual + lab restoration tracked" icon={RotateCcw} tone="amber" />
        <KpiCard label="Boundary Guarantee" value="SAFE_MODE=True" subtext="Zero real OS/firewall writes" icon={Lock} tone="emerald" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-7">
          <CardHeader title={`Simulation Executions (${executions.length})`} subtitle="Select any execution row to inspect virtual before/after control-plane state" />
          {loading && !simData ? (
            <SkeletonTable rows={6} />
          ) : executions.length === 0 ? (
            <EmptyState title="No Simulation Executions Recorded Yet" description="Authorize a CyberHeal proposal or run an E2E lifecycle to inspect virtual state transitions." />
          ) : (
            <DataTable
              rows={executions}
              rowKey={(r) => r.execution_id}
              selectedRowKey={selectedExec?.execution_id}
              onRowClick={(r) => setSelectedExec(r)}
              pageSize={8}
              searchPlaceholder="Search incident, action, target, status..."
              columns={[
                { key: 'execution_id', label: 'Execution ID', render: (r) => <span className="font-mono text-[11px] font-semibold">{r.execution_id}</span> },
                {
                  key: 'incident_id',
                  label: 'Incident',
                  render: (r) => (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onNavigate('incident_management', { incidentId: r.incident_id });
                      }}
                      className="font-mono text-blue-600 hover:underline"
                    >
                      {r.incident_id}
                    </button>
                  ),
                },
                { key: 'simulated_action', label: 'Action', render: (r) => <Badge tone="blue">{r.simulated_action || r.action_type}</Badge> },
                { key: 'simulated_target', label: 'Target', render: (r) => <span className="font-mono">{r.simulated_target || r.target_asset}</span> },
                {
                  key: 'simulation_status',
                  label: 'Mode / Status',
                  render: (r) => {
                    const isLab = String(r.execution_id || '').startsWith('LABEXEC-') || String(r.simulation_status || '').includes('LAB_ISOLATED');
                    return (
                      <div className="flex items-center gap-1 flex-wrap">
                        <Badge tone={isLab ? 'amber' : 'neutral'}>{isLab ? 'ISOLATED_LAB' : 'SIMULATION'}</Badge>
                        <StatusBadge status={r.simulation_status} />
                      </div>
                    );
                  },
                },
                { key: 'rolled_back', label: 'Rollback', render: (r) => (r.rolled_back ? <StatusBadge status="ROLLED_BACK_SIMULATED" /> : <span className="text-slate-400">None</span>) },
              ]}
            />
          )}
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader title="Virtual Control-Plane State Diff" subtitle="Before vs after SAFE_MODE state" />
          {!selectedExec ? (
            <EmptyState title="Select a Simulation Row" description="Click a simulation execution to compare state_before and state_after JSON snapshots." />
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <span className="font-mono font-semibold text-slate-900">{selectedExec.execution_id}</span>
                <div className="flex items-center gap-1.5">
                  <StatusBadge status={selectedExec.simulation_status} />
                  <Button
                    size="sm"
                    variant="secondary"
                    disabled={rollbackBusy}
                    onClick={() => handleRollback(selectedExec.incident_id)}
                  >
                    <RotateCcw size={12} /> Simulated Rollback
                  </Button>
                </div>
              </div>
              <div className="font-mono text-[11px] text-slate-500">
                Idempotency: {selectedExec.idempotency_key} • Rollback Eligible: {selectedExec.rollback_eligible ? 'Yes' : 'No'} • Rolled Back: {selectedExec.rolled_back ? 'YES [SIMULATED]' : 'No'}
              </div>
              {(() => {
                const matchedVer = verifications.find((v) => v.execution_id === selectedExec.execution_id || v.incident_id === selectedExec.incident_id);
                const verEv = matchedVer ? parseSafe(matchedVer.verification_evidence_json) : {};
                const obsRaw = parseSafe(selectedExec.observed_effect_json);
                const stateAfter = parseSafe(selectedExec.state_after_json);
                const obs = Object.keys(obsRaw).length ? obsRaw : (stateAfter.observed_effect || verEv || stateAfter);
                const beforeProbes = verEv.before_probes || obs.before_probes;
                const afterProbes = verEv.after_probes || obs.after_probes;
                const isLab = String(selectedExec.execution_id || '').startsWith('LABEXEC-') || obs.execution_mode === 'ISOLATED_LAB' || stateAfter.execution_mode === 'ISOLATED_LAB';
                return (
                  <div className="space-y-2">
                    {matchedVer && (
                      <div className="p-2 rounded-lg bg-emerald-50/70 border border-emerald-200 text-[11px] text-slate-800 flex flex-wrap items-center justify-between gap-2">
                        <span>Mode: <strong>{isLab ? 'ISOLATED_LAB' : 'SIMULATION'}</strong> • Verification: <strong>{matchedVer.verification_status}</strong></span>
                        <span className="font-mono">TRR {(Number(matchedVer.threat_reduction_ratio || 0) * 100).toFixed(1)}% • Residual Risk {Number(matchedVer.residual_risk || 0).toFixed(3)}</span>
                      </div>
                    )}
                    {isLab && (beforeProbes || afterProbes) && (
                      <div className="p-2.5 rounded-lg bg-amber-50/60 border border-amber-200 text-[11px] text-slate-800 space-y-1">
                        <div className="font-semibold">Independent Laboratory Connectivity Probes (127.0.0.1)</div>
                        <div className="font-mono">
                          Before: Legit HTTP {beforeProbes?.legit_primary?.status_code ?? '—'} • Suspect HTTP {beforeProbes?.suspect_primary?.status_code ?? '—'} • Peer HTTP {beforeProbes?.unrelated_peer?.status_code ?? '—'}
                        </div>
                        <div className="font-mono">
                          After: Legit HTTP {afterProbes?.legit_primary?.status_code ?? '—'} • Suspect HTTP {afterProbes?.suspect_primary?.status_code ?? '—'} • Peer HTTP {afterProbes?.unrelated_peer?.status_code ?? '—'}
                        </div>
                      </div>
                    )}
                  </div>
                );
              })()}
              <div>
                <div className="font-semibold text-slate-700 mb-1">Virtual State BEFORE</div>
                <pre className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 font-mono text-[10px] overflow-x-auto max-h-36">
                  {JSON.stringify(parseSafe(selectedExec.state_before_json), null, 2)}
                </pre>
              </div>
              <div>
                <div className="font-semibold text-slate-700 mb-1">Virtual State AFTER</div>
                <pre className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 font-mono text-[10px] overflow-x-auto max-h-36">
                  {JSON.stringify(parseSafe(selectedExec.state_after_json), null, 2)}
                </pre>
              </div>
              {(selectedExec.observed_effect_json || selectedExec.state_after_json) && (
                <div>
                  <div className="font-semibold text-slate-700 mb-1">Observed Simulation Effect</div>
                  <pre className="p-2.5 rounded-lg bg-blue-50/50 border border-blue-200 font-mono text-[10px] overflow-x-auto max-h-32">
                    {JSON.stringify(parseSafe(selectedExec.observed_effect_json) || parseSafe(selectedExec.state_after_json), null, 2)}
                  </pre>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* Verification Table */}
      <Card>
        <CardHeader title={`Post-Response Verification Records (${verifications.length})`} subtitle="Honest TRR, residual risk, and historical separation checks" />
        <DataTable
          rows={verifications}
          rowKey={(r) => r.verification_id}
          pageSize={8}
          columns={[
            { key: 'verification_id', label: 'Verification ID', render: (r) => <span className="font-mono text-[11px]">{r.verification_id}</span> },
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
            { key: 'verification_status', label: 'Status', render: (r) => <StatusBadge status={r.verification_status} /> },
            { key: 'threat_reduction_ratio', label: 'TRR', render: (r) => <strong className="tabular-nums">{(Number(r.threat_reduction_ratio || 0) * 100).toFixed(1)}%</strong> },
            { key: 'residual_risk', label: 'Residual Risk', render: (r) => <span className="tabular-nums">{Number(r.residual_risk || 0).toFixed(3)}</span> },
            { key: 'remaining_uncertainty', label: 'Uncertainty / Note', render: (r) => <span className="text-[11px] text-slate-600">{r.remaining_uncertainty}</span> },
            { key: 'verified_ts', label: 'Verified', render: (r) => <span>{formatTimestamp(r.verified_ts)}</span> },
          ]}
        />
      </Card>
    </div>
  );
}
