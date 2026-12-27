import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Cpu,
  Download,
  Lock,
  Play,
  Power,
  RefreshCw,
  ShieldAlert,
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
  StatusBadge,
} from './ui/Primitives';
import DataTable from './ui/DataTable';
import { MultiLineChart, VerticalBarChart } from './charts/Charts';
import { API_BASE, apiFetch, exportRowsToCsv, formatTimestamp } from '../utils/api';

const fmt = (v, digits = 4) =>
  v === null || v === undefined || v === '' || Number.isNaN(Number(v)) ? 'N/A' : Number(v).toFixed(digits);

export function useShadowEndpoint(path, refreshSignal) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);

  const reload = useCallback(async () => {
    try {
      const res = await apiFetch(path);
      setData(res);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    reload();
  }, [reload, refreshSignal]);

  return { data, error, loading, reload };
}

/* ---------------- Module A: SOC Overview ---------------- */
export function ShadowOverviewCard({ onNavigate, refreshSignal }) {
  const { data: status } = useShadowEndpoint('/api/v1/shadow/status', refreshSignal);
  const { data: latest } = useShadowEndpoint('/api/v1/shadow/predictions?limit=5', refreshSignal);
  const { data: liveSt } = useShadowEndpoint('/api/v1/monitor/live/status', refreshSignal);
  const latestItem = (latest?.items || [])[0] || null;
  const mon = liveSt?.monitor_status || {};
  const rd = liveSt?.readiness || {};

  return (
    <Card>
      <CardHeader
        title="Production vs Shadow Intelligence Isolation"
        subtitle="Non-executing research pipeline (Candidates D, E & F) isolated from live monitoring & trigger gates"
        icon={ShieldCheck}
        action={
          <div className="flex items-center gap-2">
            <StatusBadge status={mon?.status || 'IDLE'} />
            <StatusBadge status={status?.emergency_locked ? 'EMERGENCY_LOCKED' : status?.effective_active ? 'SHADOW_ACTIVE' : 'SHADOW_STANDBY'} />
            <Button variant="ghost" size="sm" onClick={() => onNavigate('network_monitoring')}>
              Live Monitor
            </Button>
            <Button variant="ghost" size="sm" onClick={() => onNavigate('world_model')}>
              Research Registry
            </Button>
          </div>
        }
      />
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3 text-xs">
        <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
          <div className="text-slate-500">Live Capture & Shadow</div>
          <div className="font-semibold text-slate-900 mt-1">
            {mon?.mode || 'STANDBY'} • {status?.emergency_locked ? 'Locked' : status?.effective_active ? 'Active' : 'Disabled'}
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5 truncate">Readiness: {rd?.readiness_status || 'N/A'}</div>
        </div>
        <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
          <div className="text-slate-500">Source Provenance</div>
          <div className="font-semibold text-slate-900 mt-1">
            {latestItem ? (latestItem.domain === 'live_280d' ? 'Live Interface Passive Capture' : 'Recorded Offline Replay') : 'Standby / No Replay'}
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5 truncate">{latestItem?.source_dataset || 'N/A'}</div>
        </div>
        <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
          <div className="text-slate-500">Research Early Warnings</div>
          <div className="font-semibold text-slate-900 mt-1 tabular-nums">
            {status?.completed_predictions ?? 0} evals
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5 tabular-nums">
            Abstained: {status?.abstained_count ?? 0}
          </div>
        </div>
        <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
          <div className="text-slate-500">Shadow Latency (p50)</div>
          <div className="font-semibold text-blue-700 mt-1 tabular-nums font-mono">
            {status?.latency_p50_ms !== null && status?.latency_p50_ms !== undefined ? `${status.latency_p50_ms} ms` : 'N/A'}
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5 tabular-nums font-mono">
            p99: {status?.latency_p99_ms ?? 'N/A'} ms
          </div>
        </div>
        <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
          <div className="text-slate-500">Evidence Reliability</div>
          <div className="font-semibold text-slate-900 mt-1 tabular-nums">
            {latestItem ? fmt(latestItem.evidence_reliability, 3) : 'N/A'}
          </div>
          <div className="text-[11px] text-slate-500 mt-0.5 truncate">
            Rec: {latestItem?.alert_recommendation || 'N/A'}
          </div>
        </div>
        <div className="p-3 rounded-lg bg-emerald-50/70 border border-emerald-200">
          <div className="text-emerald-700 font-medium">Execution Safety</div>
          <div className="font-semibold text-emerald-900 mt-1">SAFE_MODE=True</div>
          <div className="text-[11px] text-emerald-700 mt-0.5">All Candidates Unpromoted</div>
        </div>
      </div>
    </Card>
  );
}

/* ---------------- Module B: World Model Registry & Multi-Horizon Tab ---------------- */
export function ResearchRegistryAndFusionTab({ refreshSignal }) {
  const { data: reg, reload: reloadReg } = useShadowEndpoint('/api/v1/shadow/registry', refreshSignal);
  const { data: preds, reload: reloadPreds } = useShadowEndpoint('/api/v1/shadow/predictions?limit=30', refreshSignal);
  const { data: cal } = useShadowEndpoint('/api/v1/shadow/calibration', refreshSignal);
  const { data: st } = useShadowEndpoint('/api/v1/shadow/status', refreshSignal);

  const models = reg?.models || [];
  const prepContracts = Object.fromEntries((reg?.preprocessing_contracts || []).map((c) => [c.model_id, c]));
  const items = preds?.items || [];
  const cseCal = cal?.calibration_comparison?.cse18_unseen_test || {};
  const lastPrep = st?.last_preprocessing || items[0]?.explanation?.preprocessing || {};
  const lastDom = st?.last_domain_assessment || items[0]?.explanation?.domain_assessment || {};

  return (
    <div className="space-y-4">
      <NoticeBanner tone="amber" icon={AlertTriangle} title="RESEARCH ONLY — Shadow Model Registry & Multi-Horizon Output">
        Active Production model remains frozen (`best_model.pt`). Candidates C, D1–D4, E1–E3, and F1–F3 are UNPROMOTED research artifacts and never trigger CyberHeal remediation.
      </NoticeBanner>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
        <KpiCard
          label="Preprocessing Contract"
          value={lastPrep?.schema_version || '2.0.0-research'}
          subtext={lastPrep?.scaler_kind ? `${lastPrep.scaler_kind} • symlog=${String(Boolean(lastPrep.use_symlog))}` : 'Artifact-verified standby'}
          tone="blue"
        />
        <KpiCard
          label="Domain Compatibility"
          value={lastDom?.compatibility_status || 'STANDBY'}
          subtext={`Score: ${lastDom?.domain_compatibility !== undefined ? fmt(lastDom.domain_compatibility, 2) : 'N/A'} • OOD |z|>3: ${lastPrep?.ood_z_gt3_frac !== undefined ? `${(Number(lastPrep.ood_z_gt3_frac) * 100).toFixed(1)}%` : 'N/A'}`}
          tone={lastDom?.force_abstain ? 'red' : lastDom?.ood_detected ? 'amber' : 'emerald'}
        />
        <KpiCard
          label="OOD & Abstention Status"
          value={`${st?.ood_count ?? 0} OOD / ${st?.abstained_count ?? 0} Abstain`}
          subtext={lastDom?.abstain_reason || 'Abstention gates enforced'}
          tone={st?.abstained_count > 0 ? 'amber' : 'slate'}
        />
        <KpiCard
          label="Prediction Coverage"
          value={st?.coverage_pct !== undefined ? `${st.coverage_pct}%` : '100%'}
          subtext={`Processed ${st?.completed_predictions ?? 0} • Shed ${st?.dropped_queue_full ?? 0}`}
          tone={Number(st?.coverage_pct ?? 100) >= 95 ? 'emerald' : 'amber'}
        />
        <KpiCard
          label="Shadow Inference Latency"
          value={st?.latency_p50_ms !== null && st?.latency_p50_ms !== undefined ? `${st.latency_p50_ms} ms` : 'N/A'}
          subtext={`p95: ${st?.latency_p95_ms ?? 'N/A'} ms • batch=${st?.mean_microbatch_size ?? st?.microbatch_size ?? 1}`}
          tone="blue"
        />
      </div>

      <Card>
        <CardHeader
          title={`Research Model Registry (${models.length} Registered Models)`}
          subtitle={`Present artifacts: ${reg?.present_artifacts_count ?? 0}/${models.length} • Promoted candidates: ${reg?.promoted_candidates_count ?? 0}`}
          icon={Cpu}
          action={
            <Button variant="secondary" size="sm" onClick={() => { reloadReg(); reloadPreds(); }}>
              <RefreshCw size={13} /> Refresh Registry
            </Button>
          }
        />
        <DataTable
          rows={models}
          rowKey={(r) => r.model_id}
          pageSize={10}
          searchPlaceholder="Filter model ID, domain, architecture, preprocessing..."
          columns={[
            { key: 'model_id', label: 'Model ID', render: (r) => <span className="font-mono text-xs font-semibold text-slate-900">{r.model_id}</span> },
            { key: 'family', label: 'Family', render: (r) => <Badge tone={r.promotion_status === 'ACTIVE_PRODUCTION' ? 'emerald' : 'blue'}>{r.family}</Badge> },
            { key: 'feature_dim', label: 'Dim', render: (r) => <span className="font-mono tabular-nums">{r.feature_dim}D</span> },
            { key: 'domain', label: 'Domain', render: (r) => <Badge tone="neutral">{r.domain}</Badge> },
            {
              key: 'prep_contract',
              label: 'Preprocessing Contract',
              render: (r) => {
                const c = prepContracts[r.model_id];
                return (
                  <span className="text-[11px] font-mono text-slate-700">
                    {c ? `${c.scaler_kind} (${c.contract_status})` : r.preprocessing_requirements}
                  </span>
                );
              },
            },
            { key: 'supported_horizons_sec', label: 'Horizons', render: (r) => <span className="font-mono text-[11px]">{(r.supported_horizons_sec || []).length ? r.supported_horizons_sec.join(', ') : 'None (Index/Tabular)'}</span> },
            { key: 'promotion_status', label: 'Status', render: (r) => <StatusBadge status={r.promotion_status} /> },
            { key: 'known_limitations', label: 'Disclosed Limitations', render: (r) => <span className="text-[11px] text-slate-600">{(r.known_limitations || [])[0] || 'N/A'}</span> },
          ]}
        />
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-8">
          <CardHeader
            title={`Shadow Predictions (${preds?.total ?? 0} Stored)`}
            subtitle="Separates current attack probability, multi-horizon hazard (30s–300s), uncertainty, OOD compatibility & abstention reasons"
          />
          {items.length === 0 ? (
            <EmptyState
              title="No Shadow Evaluations Recorded Yet"
              description="Enable shadow mode and run recorded dataset replay in Traffic Replay Studio to populate live multi-horizon forecasts."
            />
          ) : (
            <DataTable
              rows={items}
              rowKey={(r) => r.prediction_id}
              pageSize={6}
              columns={[
                { key: 'source_dataset', label: 'Dataset' },
                { key: 'model_id', label: 'Routed Model', render: (r) => <span className="font-mono text-[11px]">{r.model_id}</span> },
                { key: 'current_attack_prob', label: 'Curr Prob', render: (r) => <span className="tabular-nums font-semibold">{fmt(r.current_attack_prob, 3)}</span> },
                { key: 'hazard_300s', label: 'H=300s', render: (r) => <span className="tabular-nums">{r.hazard_300s !== null && r.hazard_300s !== undefined ? fmt(r.hazard_300s, 3) : 'N/A'}</span> },
                { key: 'uncertainty', label: 'Unc / Latency', render: (r) => <span className="tabular-nums text-[11px]">{fmt(r.uncertainty, 3)} • {fmt(r.latency_ms, 1)}ms</span> },
                {
                  key: 'ood_compat',
                  label: 'OOD / Compat',
                  render: (r) => {
                    const cs = r.explanation?.compatibility_status || (r.explanation?.ood_detected ? 'OOD_DETECTED' : 'COMPATIBLE');
                    return <Badge tone={r.explanation?.ood_detected ? 'amber' : 'emerald'}>{cs}</Badge>;
                  },
                },
                {
                  key: 'alert_recommendation',
                  label: 'Policy & Abstention',
                  render: (r) => (
                    <div className="space-y-0.5">
                      <Badge tone={r.abstention_status ? 'amber' : 'blue'}>{r.alert_recommendation}</Badge>
                      {r.abstention_reason && <div className="text-[10px] text-amber-700 truncate max-w-[160px]" title={r.abstention_reason}>{r.abstention_reason}</div>}
                    </div>
                  ),
                },
              ]}
            />
          )}
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader title="CSE-18 Unseen Calibration Metrics" subtitle="H=300s ECE / Brier / NLL comparison" />
          <div className="space-y-2 text-xs">
            {['uncalibrated', 'temperature', 'platt', 'isotonic', 'F3_MoE_DomainSpecificPlatt'].map((k) => {
              const m = cseCal[k];
              return (
                <div key={k} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
                  <span className="font-medium text-slate-800">{k}</span>
                  <span className="font-mono text-[11px] text-slate-600 tabular-nums">
                    ECE {fmt(m?.ece, 4)} • Brier {fmt(m?.brier, 4)}
                  </span>
                </div>
              );
            })}
          </div>
        </Card>
      </div>
    </div>
  );
}

/* ---------------- Module C: Threat Intelligence Tab ---------------- */
export function ShadowThreatEvidenceTab({ refreshSignal }) {
  const { data: preds, reload } = useShadowEndpoint('/api/v1/shadow/predictions?limit=25', refreshSignal);
  const items = preds?.items || [];

  return (
    <div className="space-y-4">
      <NoticeBanner tone="blue" icon={ShieldAlert} title="Evidence Separation: Statistical Anomalies vs Experimental Neural Models (Not Confirmed Attacks)">
        Independent MAD+EWMA statistical anomalies, non-probability forecast excursions, and unpromoted experimental neural probabilities (E1/F3) are displayed in distinct columns. Unverified or OOD-flagged experimental predictions trigger abstention and are never treated as confirmed security attacks.
      </NoticeBanner>
      <Card>
        <CardHeader
          title="Shadow Threat Evidence & Independent Statistical Baseline Separation"
          subtitle="Provenance-tracked assessments separating non-probability statistical drift from experimental predictions"
          action={<Button variant="secondary" size="sm" onClick={reload}><RefreshCw size={13} /> Refresh</Button>}
        />
        {items.length === 0 ? (
          <EmptyState title="No Shadow Threat Assessments Yet" description="Run recorded shadow replay in Traffic Replay Studio to populate threat evidence cards." />
        ) : (
          <DataTable
            rows={items}
            rowKey={(r) => r.prediction_id}
            pageSize={8}
            columns={[
              { key: 'replay_session_id', label: 'Session', render: (r) => <span className="font-mono text-[11px]">{r.replay_session_id}</span> },
              { key: 'domain', label: 'Domain / Compat', render: (r) => <div className="space-y-0.5"><Badge tone="neutral">{r.domain}</Badge><div className="text-[10px] text-slate-500">{r.explanation?.compatibility_status || 'N/A'}</div></div> },
              { key: 'stat_anom', label: 'Stat Anomaly (Non-Prob)', render: (r) => <span className="tabular-nums font-medium text-indigo-700">{fmt(r.explanation?.statistical_baseline?.statistical_anomaly_score ?? r.network_anomaly_score, 3)}</span> },
              { key: 'current_attack_prob', label: 'Exp Neural Prob (Unpromoted)', render: (r) => <span className="tabular-nums font-semibold">{fmt(r.current_attack_prob, 3)}</span> },
              { key: 'future_attack_prob', label: 'Future Prob (30–300s)', render: (r) => <span className="tabular-nums">{r.future_attack_prob !== null && r.future_attack_prob !== undefined ? fmt(r.future_attack_prob, 3) : 'N/A (No Timestamps)'}</span> },
              { key: 'evidence_reliability', label: 'Reliability / Disagree', render: (r) => <span className="tabular-nums text-[11px]">{fmt(r.evidence_reliability, 2)} / {fmt(r.model_disagreement, 2)}</span> },
              { key: 'abstention_status', label: 'Gate Decision', render: (r) => r.abstention_status ? <Badge tone="amber">ABSTAIN: {r.abstention_reason || 'OOD / Unverified'}</Badge> : <Badge tone="emerald">Experimental Supported</Badge> },
              { key: 'model_id', label: 'Provenance', render: (r) => <span className="font-mono text-[11px]">{r.model_id}</span> },
            ]}
          />
        )}
      </Card>
    </div>
  );
}

/* ---------------- Module D: Traffic Replay Studio Shadow Integration ---------------- */
export function ShadowReplaySection({ refreshSignal }) {
  const { data: status, reload: reloadStatus } = useShadowEndpoint('/api/v1/shadow/status', refreshSignal);
  const { data: sessions, reload: reloadSess } = useShadowEndpoint('/api/v1/shadow/sessions', refreshSignal);
  const { data: traj, reload: reloadTraj } = useShadowEndpoint('/api/v1/shadow/trajectories?limit=60', refreshSignal);
  const [datasetChoice, setDatasetChoice] = useState('cse18_known_test');
  const [maxWindows, setMaxWindows] = useState(12);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const [msg, setMsg] = useState(null);

  const toggleShadow = async (enable) => {
    setBusy(true);
    setErr(null);
    try {
      await apiFetch(`/api/v1/shadow/${enable ? 'enable' : 'disable'}`, {
        method: 'POST',
        body: JSON.stringify({ reason: `${enable ? 'Enable' : 'Disable'} via Traffic Replay Studio` }),
      });
      setMsg(`Shadow intelligence ${enable ? 'enabled for offline replay' : 'disabled cleanly'}.`);
      reloadStatus();
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };

  const runDatasetReplay = async () => {
    setBusy(true);
    setErr(null);
    try {
      const res = await apiFetch('/api/v1/shadow/replay-dataset', {
        method: 'POST',
        body: JSON.stringify({ dataset: datasetChoice, max_windows: Number(maxWindows), start_offset: 0 }),
      });
      setMsg(`Evaluated ${res.windows_evaluated} recorded windows from ${res.dataset} (${res.replay_session_id}) in isolated shadow mode.`);
      reloadStatus();
      reloadSess();
      reloadTraj();
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };

  const chartPts = (traj?.points || []).map((p, idx) => ({
    label: `#${idx + 1}`,
    current_prob: Number(p.current_attack_prob || 0),
    operational_risk: Number(p.operational_risk || 0),
    reliability: Number(p.evidence_reliability || 0),
  }));

  return (
    <Card>
      <CardHeader
        title="Recorded Dataset Shadow Replay & Research Threat Timeline"
        subtitle="Isolated research replay over materialized CSE-18, CTU-13 & CIC-17 recordings (never transmits network packets)"
        icon={Activity}
        action={<StatusBadge status={status?.effective_active ? 'SHADOW_ACTIVE' : 'SHADOW_STANDBY'} />}
      />
      <ErrorBanner error={err} />
      {msg && <div className="mb-3 p-2.5 rounded-lg bg-emerald-50 border border-emerald-200 text-xs text-emerald-800">{msg}</div>}

      <div className="grid grid-cols-1 md:grid-cols-4 gap-3 text-xs mb-4">
        <div>
          <label className="block font-medium text-slate-700 mb-1">Recorded Dataset Slice</label>
          <select
            value={datasetChoice}
            onChange={(e) => setDatasetChoice(e.target.value)}
            className="w-full px-2.5 py-2 rounded-lg border border-slate-200 bg-white text-slate-800"
          >
            <option value="cse18_known_test">CSE-CIC-IDS2018 Known Test (280-D)</option>
            <option value="cse18_unseen_test">CSE-CIC-IDS2018 Unseen Test (280-D)</option>
            <option value="ctu13_murlo_holdout">CTU-13 Murlo Holdout (65-D Native)</option>
            <option value="ctu13_known_test">CTU-13 Known Test (65-D Native)</option>
            <option value="cic17_known_test">CIC-IDS2017 Known Test (No Hazard)</option>
          </select>
        </div>
        <div>
          <label className="block font-medium text-slate-700 mb-1">Windows Batch (max 40)</label>
          <input
            type="number"
            min={1}
            max={40}
            value={maxWindows}
            onChange={(e) => setMaxWindows(e.target.value)}
            className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-slate-800 tabular-nums"
          />
        </div>
        <div className="md:col-span-2 flex flex-wrap items-end gap-2">
          <Button variant={status?.effective_active ? 'secondary' : 'primary'} disabled={busy || status?.emergency_locked} onClick={() => toggleShadow(!status?.effective_active)}>
            <Power size={13} /> {status?.effective_active ? 'Disable Shadow' : 'Enable Shadow Mode'}
          </Button>
          <Button variant="primary" disabled={busy || !status?.effective_active} onClick={runDatasetReplay}>
            <Play size={13} /> Run Recorded Shadow Replay
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-7">
          <MultiLineChart
            data={chartPts}
            height={210}
            series={[
              { key: 'current_prob', label: 'Current Prob', color: '#2563eb' },
              { key: 'operational_risk', label: 'Operational Risk', color: '#d97706' },
              { key: 'reliability', label: 'Evidence Reliability', color: '#059669' },
            ]}
          />
        </div>
        <div className="lg:col-span-5">
          <DataTable
            rows={sessions?.sessions || []}
            rowKey={(r) => r.replay_session_id}
            pageSize={4}
            searchable={false}
            columns={[
              { key: 'replay_session_id', label: 'Session ID', render: (r) => <span className="font-mono text-[11px]">{r.replay_session_id}</span> },
              { key: 'domain', label: 'Domain' },
              { key: 'total_windows', label: 'Win', render: (r) => <span className="tabular-nums">{r.total_windows}</span> },
              { key: 'peak_operational_risk', label: 'Peak Risk', render: (r) => <span className="tabular-nums font-semibold">{fmt(r.peak_operational_risk, 3)}</span> },
              { key: 'mean_latency_ms', label: 'Latency', render: (r) => <span className="tabular-nums">{fmt(r.mean_latency_ms, 2)} ms</span> },
            ]}
          />
        </div>
      </div>
    </Card>
  );
}

/* ---------------- Module E: Analytics & Research Phase 6.4/6.5 Tab ---------------- */
export function Phase64FusionResearchTab({ refreshSignal }) {
  const { data: comp } = useShadowEndpoint('/api/v1/shadow/comparisons', refreshSignal);

  const compRows = comp?.comparison_table || [];
  const kpiRows = comp?.event_level_kpis || [];
  const disclosures = comp?.provenance_disclosures || [];

  const [exportErr, setExportErr] = useState(null);

  const downloadExport = async (fmtType) => {
    setExportErr(null);
    try {
      const opToken = window.sessionStorage.getItem('trinetra_operator_token') || '';
      const res = await fetch(`${API_BASE}/api/v1/shadow/export?fmt=${fmtType}&limit=200`, {
        headers: opToken ? { 'X-TRINETRA-Token': opToken } : {},
      });
      if (res.status === 401) {
        window.dispatchEvent(new CustomEvent('trinetra:auth-required', { detail: { path: '/api/v1/shadow/export', status: 401 } }));
        throw new Error('Operator token required (HTTP 401) to export shadow telemetry');
      }
      if (!res.ok) throw new Error(`Export failed HTTP ${res.status}`);
      const txt = await res.text();
      const blob = new Blob([txt], { type: fmtType === 'csv' ? 'text/csv' : 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `trinetra_shadow_telemetry.${fmtType}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportErr(err?.message || String(err));
    }
  };

  return (
    <div className="space-y-4">
      {exportErr && <ErrorBanner error={exportErr} onRetry={() => setExportErr(null)} />}
      <NoticeBanner tone="amber" icon={AlertTriangle} title="Scientific Provenance & Disclosure Rules (Phase 6.4 / 6.5)">
        <ul className="list-disc pl-4 space-y-0.5 text-xs">
          {disclosures.map((d, i) => <li key={i}>{d}</li>)}
        </ul>
      </NoticeBanner>

      <Card>
        <CardHeader
          title="Phase 6.4/6.5 Multi-Model Threat Fusion Comparison (Candidate F vs E vs D vs HistGBDT)"
          subtitle="Evaluation splits strictly labeled: Dev Benchmarks (CSE-18/CTU-13) vs Holdout (Murlo naive for E3/F, previously seen by D4)"
          action={
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => exportRowsToCsv('trinetra_phase64_comparison.csv', compRows)}>
                <Download size={13} /> Export Metrics CSV
              </Button>
              <Button variant="secondary" size="sm" onClick={() => downloadExport('json')}>
                <Download size={13} /> Export Telemetry JSON
              </Button>
            </div>
          }
        />
        <DataTable
          rows={compRows}
          rowKey={(r, i) => `${r.split}-${r.task}-${r.model}-${i}`}
          pageSize={10}
          columns={[
            { key: 'split', label: 'Evaluation Split' },
            { key: 'task', label: 'Task', render: (r) => <Badge tone={r.task === 'future_300s_hazard' ? 'blue' : 'neutral'}>{r.task}</Badge> },
            { key: 'model', label: 'Model', render: (r) => <span className="font-semibold">{r.model}</span> },
            { key: 'roc_auc', label: 'ROC-AUC', render: (r) => <strong className="tabular-nums text-blue-700">{fmt(r.roc_auc, 4)}</strong> },
            { key: 'pr_auc', label: 'PR-AUC', render: (r) => <span className="tabular-nums">{fmt(r.pr_auc, 4)}</span> },
            { key: 'brier', label: 'Brier', render: (r) => <span className="tabular-nums">{fmt(r.brier, 4)}</span> },
            { key: 'ece', label: 'ECE', render: (r) => <span className="tabular-nums">{fmt(r.ece, 4)}</span> },
            { key: 'nll', label: 'NLL', render: (r) => <span className="tabular-nums">{fmt(r.nll, 4)}</span> },
          ]}
        />
      </Card>

      <Card>
        <CardHeader
          title="Decision Policy Event Recall, False Alarms/hr, Lead Time & Abstention (1% / 2% / 5% Calib FPR)"
          subtitle="Persistence + hysteresis + cooldown deduplication evaluated on held-out test streams"
        />
        <DataTable
          rows={kpiRows}
          rowKey={(r, i) => `${r.model}-${r.split}-${r.target_fpr}-${i}`}
          pageSize={10}
          columns={[
            { key: 'model', label: 'Model' },
            { key: 'split', label: 'Split' },
            { key: 'target_fpr', label: 'Calib FPR', render: (r) => <Badge tone="neutral">{r.target_fpr}</Badge> },
            { key: 'policy_emitted_fpr', label: 'Emitted FPR', render: (r) => <span className="tabular-nums">{fmt(r.policy_emitted_fpr, 4)}</span> },
            { key: 'policy_fa_per_hr', label: 'FA / hr', render: (r) => <span className="tabular-nums font-semibold">{fmt(r.policy_fa_per_hr, 2)}</span> },
            { key: 'event_recall_elev_or_high', label: 'Event Recall', render: (r) => <span className="tabular-nums text-emerald-700 font-semibold">{r.event_recall_elev_or_high ? `${(Number(r.event_recall_elev_or_high) * 100).toFixed(1)}%` : 'N/A'}</span> },
            { key: 'median_lead_time_s', label: 'Median Lead', render: (r) => <span className="tabular-nums">{r.median_lead_time_s ? `${r.median_lead_time_s}s` : 'N/A'}</span> },
            { key: 'abstention_rate', label: 'Abstain', render: (r) => <span className="tabular-nums">{fmt(r.abstention_rate, 3)}</span> },
          ]}
        />
      </Card>
    </div>
  );
}

/* ---------------- Module F: Agent Command Centre Offline Simulation Section ---------------- */
export function OfflineCyberHealSimSection({ refreshSignal }) {
  const { data: sim } = useShadowEndpoint('/api/v1/shadow/offline-simulations', refreshSignal);
  const scenarios = sim?.scenarios || [];

  return (
    <Card>
      <CardHeader
        title={`Isolated Research CyberHeal Workflows (${scenarios.length} Scenarios — SIMULATION ONLY)`}
        subtitle="Risk intake -> diagnosis handoff -> Guardian gate -> approval -> dry-run execution -> verification -> rollback -> hash-chained audit"
        icon={ShieldCheck}
        action={<Badge tone="amber">SIMULATION ONLY • SAFE_MODE=True</Badge>}
      />
      {scenarios.length === 0 ? (
        <EmptyState title="No Offline Simulation Records Found" description="Run Phase 6.4/6.5 offline simulation to inspect end-to-end Guardian & rollback provenance." />
      ) : (
        <DataTable
          rows={scenarios}
          rowKey={(r) => r.scenario_name}
          pageSize={10}
          columns={[
            { key: 'scenario_name', label: 'Simulation Scenario', render: (r) => <span className="font-mono text-xs font-semibold">{r.scenario_name}</span> },
            { key: 'alert_level', label: 'Policy Alert', render: (r) => <Badge tone={r.abstained ? 'amber' : 'blue'}>{r.alert_level}</Badge> },
            { key: 'guardian_decision', label: 'Guardian Decision', render: (r) => <StatusBadge status={r.guardian_decision} /> },
            { key: 'human_approval_status', label: 'Approval', render: (r) => <StatusBadge status={r.human_approval_status} /> },
            { key: 'simulation_status', label: 'Dry-Run Sim', render: (r) => <Badge tone="neutral">{r.simulation_status}</Badge> },
            { key: 'verification_status', label: 'Verification', render: (r) => <span className="text-[11px]">{r.verification_status}</span> },
            { key: 'rollback_status', label: 'Rollback', render: (r) => <span className="text-[11px] font-mono">{r.rollback_status || 'None'}</span> },
            { key: 'audit_chain_valid', label: 'Audit Chain', render: (r) => r.audit_chain_valid ? <Badge tone="emerald">VALID ({r.audit_event_count})</Badge> : <Badge tone="red">INVALID</Badge> },
          ]}
        />
      )}
    </Card>
  );
}

/* ---------------- Module G: Guardian & Safety Shadow Controls Card ---------------- */
export function ShadowSafetyControlsCard({ refreshSignal }) {
  const { data: status, reload: reloadSt } = useShadowEndpoint('/api/v1/shadow/status', refreshSignal);
  const { data: ctrlEvs, reload: reloadEvs } = useShadowEndpoint('/api/v1/shadow/control-events', refreshSignal);
  const { data: liveSt } = useShadowEndpoint('/api/v1/monitor/live/status', refreshSignal);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);

  const act = async (ep) => {
    setBusy(true);
    setErr(null);
    try {
      await apiFetch(`/api/v1/shadow/${ep}`, { method: 'POST', body: JSON.stringify({ reason: `Guardian console ${ep}` }) });
      reloadSt();
      reloadEvs();
    } catch (e) {
      setErr(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card>
      <CardHeader
        title="Shadow Isolation, Live Capture Authorization & Emergency Controls"
        subtitle="Research models and live observations cannot bypass Guardian or trigger real remediation (SAFE_MODE=True)"
        icon={Lock}
        action={
          <div className="flex items-center gap-2">
            {status?.emergency_locked ? (
              <Button variant="secondary" size="sm" disabled={busy} onClick={() => act('clear-emergency')}>
                Clear Emergency Lock
              </Button>
            ) : (
              <Button variant="danger" size="sm" disabled={busy} onClick={() => act('emergency-shutdown')}>
                Emergency Shadow Shutdown
              </Button>
            )}
          </div>
        }
      />
      <ErrorBanner error={err} />
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 mb-4 text-xs">
        <KpiCard label="Shadow Isolation" value={status?.production_isolation_enforced ? 'STRICT' : 'UNKNOWN'} tone="emerald" />
        <KpiCard label="Emergency Lock" value={status?.emergency_locked ? 'LOCKED' : 'CLEAR'} tone={status?.emergency_locked ? 'red' : 'emerald'} />
        <KpiCard label="Live Capture Auth" value={liveSt?.authorization?.authorized ? 'GRANTED' : 'NONE / PASSIVE'} tone={liveSt?.authorization?.authorized ? 'blue' : 'slate'} />
        <KpiCard label="Abstentions Triggered" value={status?.abstained_count ?? 0} tone="amber" />
      </div>
      <DataTable
        rows={ctrlEvs?.events || []}
        rowKey={(r) => r.event_id}
        pageSize={5}
        searchable={false}
        columns={[
          { key: 'event_type', label: 'Control / Fault Event', render: (r) => <Badge tone={String(r.event_type).includes('EMERGENCY') || String(r.event_type).includes('REJECT') ? 'red' : 'blue'}>{r.event_type}</Badge> },
          { key: 'actor', label: 'Actor' },
          { key: 'reason', label: 'Reason' },
          { key: 'event_hash', label: 'Hash', render: (r) => <span className="font-mono text-[10px]">{String(r.event_hash || '').slice(0, 14)}...</span> },
          { key: 'created_at_utc', label: 'Timestamp UTC' },
        ]}
      />
    </Card>
  );
}

/* ---------------- Module H: System Health Shadow Worker Card ---------------- */
export function ShadowWorkerHealthCard({ refreshSignal }) {
  const { data: h } = useShadowEndpoint('/api/v1/shadow/health', refreshSignal);
  const { data: liveSt } = useShadowEndpoint('/api/v1/monitor/live/status', refreshSignal);
  const monH = liveSt?.monitor_health || {};
  const rd = liveSt?.readiness || {};

  return (
    <Card>
      <CardHeader
        title="Capture Worker, Shadow Intelligence Worker & Telemetry DB Health"
        subtitle="Bounded capture/shadow queues, lazy LRU cache (max 2 models), isolated WAL storage & resource guard headroom"
        icon={Cpu}
        action={<StatusBadge status={h?.status || 'STANDBY_DISABLED'} />}
      />
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3 text-xs">
        <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
          <div className="text-slate-500">Capture Worker & Readiness</div>
          <div className="mt-1 font-semibold text-slate-900 tabular-nums">
            Queue {monH?.packet_queue_size ?? 0}/{monH?.packet_queue_capacity ?? 10000}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500 truncate">
            {rd?.readiness_status || 'N/A'} • Drops: {monH?.packet_drops ?? 0}
          </div>
        </div>
        <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
          <div className="text-slate-500">Bounded Queue & Coverage</div>
          <div className="mt-1 font-semibold text-slate-900 tabular-nums">
            {h?.worker_health?.queue_size ?? 0}/{h?.worker_health?.max_queue_size ?? 64} ({h?.worker_health?.queue_utilization_pct ?? 0}%) • Cov {h?.worker_health?.coverage_pct ?? 100}%
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500">
            Done: {h?.worker_health?.completed_predictions ?? 0} • Shed: {h?.worker_health?.dropped_queue_full ?? 0} • Abstain: {h?.worker_health?.abstained_count ?? 0}
          </div>
        </div>
        <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
          <div className="text-slate-500">Model & Preprocessing Readiness</div>
          <div className="mt-1 font-semibold text-slate-900 font-mono">
            {(h?.models?.loaded_models || []).length}/{h?.models?.max_loaded_models ?? 2} ({h?.models?.device || 'cpu'}) • mb={h?.worker_health?.microbatch_size ?? 32}
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500 truncate">
            Prep: {h?.models?.last_preprocessing?.schema_version || 'Verified'} • {(h?.models?.preprocessors_loaded || []).join(', ') || (h?.models?.loaded_models || []).join(', ') || 'Standby'}
          </div>
        </div>
        <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
          <div className="text-slate-500">Shadow Latency (p50 / p95 / p99)</div>
          <div className="mt-1 font-semibold text-blue-700 font-mono tabular-nums">
            {h?.latency_ms?.p50 ?? 'N/A'} / {h?.latency_ms?.p95 ?? 'N/A'} / {h?.latency_ms?.p99 ?? 'N/A'} ms
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500">
            RAM Free: {h?.resources?.ram_available_gb ?? 'N/A'} GB • CUDA: {String(Boolean(h?.resources?.cuda_available))}
          </div>
        </div>
        <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
          <div className="text-slate-500">Isolated Shadow SQLite Store</div>
          <div className="mt-1 font-semibold text-slate-900 tabular-nums">
            {h?.storage?.predictions_stored ?? 0} / {h?.storage?.retention_limit ?? 5000} rows
          </div>
          <div className="mt-0.5 text-[11px] text-slate-500">
            Control events: {h?.storage?.control_events_stored ?? 0}
          </div>
        </div>
      </div>
    </Card>
  );
}

/* ---------------- Phase 6.8.2: Candidate G Multi-Domain & Calibration Panel ---------------- */
export function CandidateGResearchPanel({ refreshSignal }) {
  const { data, error, reload } = useShadowEndpoint('/api/v1/shadow/candidate-g-research', refreshSignal);
  const [selectedModel, setSelectedModel] = useState('G3_joint_domain_a');

  const trExps = data?.training_metrics?.experiments || {};
  const evalModels = data?.evaluation?.models || {};
  const cseInv = data?.evaluation?.cse18_calibration_investigation || {};
  const abls = data?.ablation_study || [];
  const compRows = (data?.model_comparison_csv || []).filter((r) => String(r.status || '').includes('PHASE6_8_2'));
  const gpuBench = data?.gpu_benchmark?.variants || {};

  const availKeys = Object.keys(evalModels);
  const activeKey = evalModels[selectedModel] ? selectedModel : (availKeys[0] || 'G3_joint_domain_a');
  const activeEval = evalModels[activeKey] || {};
  const activeTrain = trExps[activeKey] || {};

  const lossSeries = (activeTrain.history || []).map((h) => ({
    label: `Ep ${h.epoch}`,
    train_loss: Number(h.train_loss || 0),
    val_loss: Number(h.val_loss || 0),
    val_huber: Number(h.val_huber || 0),
  }));

  const selRows = activeEval?.selective_risk_coverage || [];
  const calBins = (activeEval?.current_threat?.calibration?.platt?.reliability_bins || []).filter((b) => (b.count || 0) > 0);
  const conf050 = activeEval?.current_threat?.platt_050?.confusion || {};
  const confFpr10 = activeEval?.current_threat?.platt_fpr10?.confusion || {};

  return (
    <div className="space-y-4">
      <NoticeBanner tone="amber" icon={AlertTriangle} title="RESEARCH_ONLY / SHADOW_ONLY — Phase 6.8.2 Candidate G Governance Boundary">
        Candidate G1–G3 models are experimental multi-domain architectures (RTX 3050 trained) strictly isolated under{' '}
        <code>artifacts/world_model/candidates/candidate_g/</code>. Promotion to production is <strong>FORBIDDEN</strong> and scores have zero CyberHeal trigger authority (<code>SAFE_MODE=True</code>).
      </NoticeBanner>

      <ErrorBanner error={error} onRetry={reload} />

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {(availKeys.length ? availKeys : ['G2_cic17', 'G2_cse18', 'G2_joint_domain_a', 'G2_ctu13', 'G3_joint_domain_a', 'G3_cse18_transfer', 'G3_ctu13']).map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setSelectedModel(k)}
              className={`px-2.5 py-1 rounded-lg text-xs font-medium border ${
                activeKey === k ? 'bg-blue-600 text-white border-blue-600' : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              {k}
            </button>
          ))}
        </div>
        <Button variant="secondary" size="sm" onClick={reload}>
          <RefreshCw size={13} /> Refresh Candidate G
        </Button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
        <KpiCard label="Governance Status" value="SHADOW_ONLY" subtext={`Architecture: ${activeTrain.arch_class || 'Candidate G'}`} tone="amber" />
        <KpiCard label="Parameters" value={activeEval.params ?? activeTrain.params ?? '—'} subtext={`Domain: ${activeEval.domain || activeTrain.domain_mode || '—'}`} tone="blue" />
        <KpiCard label="Best Val Loss" value={activeTrain.best_val_loss !== undefined ? Number(activeTrain.best_val_loss).toFixed(4) : '—'} subtext={`Epoch ${activeTrain.best_epoch ?? '—'} / ${activeTrain.epochs_completed ?? '—'}`} tone="slate" />
        <KpiCard label="Current ROC-AUC" value={fmt(activeEval?.current_threat?.platt_050?.roc_auc, 4)} subtext={`ECE Platt: ${fmt(activeEval?.current_threat?.calibration?.platt?.ece, 4)}`} tone="emerald" />
        <KpiCard label="Latency (CPU / GPU)" value={`${activeEval?.latency?.cpu_p50_ms ?? '—'} / ${activeEval?.latency?.gpu_p50_ms ?? '—'} ms`} subtext={`VRAM Peak: ${gpuBench[activeKey]?.max_vram_peak_mb ?? '—'} MB`} tone="slate" />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-6">
          <CardHeader
            title={`Training & Validation Loss Curve — ${activeKey}`}
            subtitle="Sequential RTX 3050 GPU training with early stopping on val_es_anc"
            icon={Activity}
          />
          <MultiLineChart
            data={lossSeries}
            height={220}
            series={[
              { key: 'train_loss', label: 'Train Loss', color: '#2563eb' },
              { key: 'val_loss', label: 'Val Loss', color: '#d97706' },
              { key: 'val_huber', label: 'Val Huber', color: '#059669' },
            ]}
          />
        </Card>

        <Card className="lg:col-span-6">
          <CardHeader
            title={`Calibration & Operating Confusion Matrix — ${activeKey}`}
            subtitle="Calibrators & FPR<=10% threshold fitted strictly on isolated calib_anc"
            icon={ShieldCheck}
          />
          <div className="grid grid-cols-2 gap-2.5 text-xs mb-3">
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Platt @ 0.50 (TP / FP / TN / FN)</div>
              <div className="font-mono font-semibold text-slate-900 mt-1">
                {conf050.tp ?? 0} / {conf050.fp ?? 0} / {conf050.tn ?? 0} / {conf050.fn ?? 0}
              </div>
              <div className="text-[11px] text-slate-500">Brier {fmt(activeEval?.current_threat?.calibration?.platt?.brier, 4)} • Uncal ECE {fmt(activeEval?.current_threat?.calibration?.uncal?.ece, 4)}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Platt @ Calib FPR&lt;=10%</div>
              <div className="font-mono font-semibold text-slate-900 mt-1">
                {confFpr10.tp ?? 0} / {confFpr10.fp ?? 0} / {confFpr10.tn ?? 0} / {confFpr10.fn ?? 0}
              </div>
              <div className="text-[11px] text-slate-500">Recall {(Number(activeEval?.current_threat?.platt_fpr10?.recall || 0) * 100).toFixed(1)}% • FPR {(Number(activeEval?.current_threat?.platt_fpr10?.fpr || 0) * 100).toFixed(1)}%</div>
            </div>
          </div>
          {calBins.length > 0 && (
            <DataTable
              searchable={false}
              pageSize={5}
              rows={calBins}
              rowKey={(r) => r.bin_idx}
              columns={[
                { key: 'bin_idx', label: 'Bin', render: (r) => `${r.low}–${r.high}` },
                { key: 'count', label: 'N' },
                { key: 'mean_pred', label: 'Pred Prob', render: (r) => fmt(r.mean_pred, 3) },
                { key: 'empirical_freq', label: 'Empirical', render: (r) => fmt(r.empirical_freq, 3) },
                { key: 'abs_gap', label: '|Gap|', render: (r) => fmt(r.abs_gap, 3) },
              ]}
            />
          )}
        </Card>
      </div>

      <Card>
        <CardHeader
          title="Multi-Domain Benchmark Comparison (Candidate G1–G3 — Objective A, B, C, D)"
          subtitle="All development benchmarks explicitly separated by domain & preprocessor; CIC-17 & live_280d pre-onset hazard remain N/A"
        />
        <DataTable
          rows={compRows}
          rowKey={(r) => r.model_name}
          pageSize={10}
          columns={[
            { key: 'model_name', label: 'Model', render: (r) => <span className="font-mono font-semibold text-xs">{r.model_name}</span> },
            { key: 'status', label: 'Status', render: (r) => <Badge tone="amber">{r.status}</Badge> },
            { key: 'primary_test_split', label: 'Dev Test Split' },
            { key: 'k1_mae', label: 'k=1 MAE', render: (r) => fmt(r.k1_mae, 4) },
            { key: 'gain_vs_persistence_pct', label: 'vs Pers', render: (r) => `${r.gain_vs_persistence_pct}%` },
            { key: 'curr_roc_auc', label: 'Curr AUC', render: (r) => <strong className="text-blue-700">{fmt(r.curr_roc_auc, 4)}</strong> },
            { key: 'curr_ece_cal', label: 'ECE', render: (r) => fmt(r.curr_ece_cal, 4) },
            { key: 'pre_onset_h300s_roc_auc', label: 'H=300s AUC', render: (r) => r.pre_onset_h300s_roc_auc },
            { key: 'cpu_p50_ms', label: 'CPU/GPU ms', render: (r) => `${r.cpu_p50_ms} / ${r.gpu_p50_ms}` },
          ]}
        />
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-6">
          <CardHeader
            title={`OOD & Selective Risk-Coverage (${selRows.length ? activeKey : 'G3 Uncertainty Models'})`}
            subtitle="Live Consumer Wi-Fi synthetic shift triggers OOD_DOMAIN_SHIFT & force_abstain=True"
          />
          {selRows.length === 0 ? (
            <EmptyState title="Select a G3 Uncertainty Variant" description="Choose G3_joint_domain_a, G3_cse18_transfer, or G3_ctu13 above to inspect risk-coverage abstention curves." />
          ) : (
            <DataTable
              searchable={false}
              pageSize={6}
              rows={selRows}
              rowKey={(r) => r.target_coverage}
              columns={[
                { key: 'actual_coverage', label: 'Coverage', render: (r) => `${(Number(r.actual_coverage) * 100).toFixed(0)}%` },
                { key: 'n_kept', label: 'Kept' },
                { key: 'selective_error', label: 'Selective Err', render: (r) => `${(Number(r.selective_error) * 100).toFixed(2)}%` },
                { key: 'selective_fpr', label: 'Sel FPR', render: (r) => `${(Number(r.selective_fpr) * 100).toFixed(2)}%` },
                { key: 'selective_roc_auc', label: 'Sel AUC', render: (r) => fmt(r.selective_roc_auc, 4) },
              ]}
            />
          )}
        </Card>

        <Card className="lg:col-span-6">
          <CardHeader
            title="CSE-18 D3-vs-D2 Scaler Investigation & Ablation Evidence"
            subtitle="Correlational ablations on CSE-18 UnseenTest_Dev (missingness masks, calibration & causal branch)"
          />
          <DataTable
            searchable={false}
            pageSize={8}
            rows={abls}
            rowKey={(r) => r.ablation}
            columns={[
              { key: 'ablation', label: 'Ablation Variant', render: (r) => <span className="font-mono text-[11px]">{r.ablation}</span> },
              { key: 'roc_auc', label: 'ROC-AUC', render: (r) => <strong>{fmt(r.roc_auc, 4)}</strong> },
              { key: 'brier', label: 'Brier', render: (r) => fmt(r.brier, 4) },
              { key: 'ece', label: 'ECE', render: (r) => fmt(r.ece, 4) },
            ]}
          />
          {cseInv?.phase6_6_3_documented_baseline && (
            <div className="mt-2 p-2.5 rounded-lg bg-blue-50/60 border border-blue-200 text-[11px] text-slate-700">
              CSE-18 Legacy D3 vs Fixed D2: Legacy Shadow (<code>0.4606</code> known / <code>0.0%</code> @ 0.60) → Fixed D2 + G1 Platt (<code>0.6175</code> unseen AUC) → Balanced G3 Joint (<code>0.7006</code> known AUC, ECE <code>0.0339</code>).
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
