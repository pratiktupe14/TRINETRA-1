import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Cpu, Play, RefreshCw, Upload, Layers, AlertTriangle, Info } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  KpiCard,
  NoticeBanner,
  SkeletonCard,
  SkeletonTable,
  StatusBadge,
  Tabs,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import {
  HorizontalBarList,
  MatrixHeatmap,
  MultiLineChart,
  VerticalBarChart,
} from '../components/charts/Charts';
import { API_BASE, apiFetch } from '../utils/api';
import { CandidateGResearchPanel, ResearchRegistryAndFusionTab } from '../components/ShadowIntelligencePanels';

export default function WorldModelPage({ onNavigate, refreshSignal }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [activeHorizon, setActiveHorizon] = useState(1);
  const [activeGroup, setActiveGroup] = useState('all');
  const [probeResult, setProbeResult] = useState(null);
  const [probing, setProbing] = useState(false);
  const [probeError, setProbeError] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState(null);
  const [researchData, setResearchData] = useState(null);
  const [tab, setTab] = useState('state_explorer');

  const loadWorldModel = useCallback(async () => {
    try {
      const [res, p43Res] = await Promise.all([
        apiFetch('/api/v1/dashboard/world-model'),
        apiFetch('/api/v1/research/predictive-validation').catch((err) => {
          setProbeError(err);
          return null;
        }),
      ]);
      setData(res);
      if (p43Res) setResearchData(p43Res);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWorldModel();
  }, [loadWorldModel, refreshSignal]);

  const handleRunProbe = async () => {
    setProbing(true);
    setProbeError(null);
    try {
      const res = await apiFetch('/api/v1/dashboard/world-model/probe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          state_vector: latestObservedVec || undefined,
          horizons: [1, 3, 5],
          delta_t: 1.0,
          top_k: 12,
          use_latest_observed: true,
        }),
      });
      setProbeResult(res);
    } catch (err) {
      setProbeError(err);
    } finally {
      setProbing(false);
    }
  };

  const handleFileUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setProbeError(null);
    try {
      const ext = file.name.toLowerCase().endsWith('.csv') ? 'csv' : 'pcap';
      const fd = new FormData();
      fd.append('file', file);
      const opTok = window.sessionStorage.getItem('trinetra_operator_token') || '';
      const res = await fetch(`${API_BASE}/api/v1/predict/${ext}?horizons=1,3,5&top_k=10`, {
        method: 'POST',
        headers: opTok ? { 'X-TRINETRA-Token': opTok } : {},
        body: fd,
      });
      if (res.status === 401) {
        window.dispatchEvent(new CustomEvent('trinetra:auth-required', { detail: { path: `/api/v1/predict/${ext}`, status: 401 } }));
        throw new Error('Operator token required (HTTP 401)');
      }
      if (!res.ok) {
        const errBody = await res.json().catch(() => ({}));
        throw new Error(errBody?.detail?.message || errBody?.detail || `Upload failed (${res.status})`);
      }
      const json = await res.json();
      setUploadResult(json);
    } catch (err) {
      setProbeError(err);
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const featureNames = data?.state_schema?.feature_names || [];
  const groups = data?.state_schema?.groups || [];
  const observedStates = data?.recent_observed_states || [];
  const latestObservedVec = probeResult?.observed_state || observedStates[observedStates.length - 1]?.state_vector || null;

  const horizonVectorObj = probeResult?.horizon_vectors?.[`k_${activeHorizon}`] || null;
  const predictedVec = horizonVectorObj?.predicted_state || null;
  const deltaVec = horizonVectorObj?.predicted_delta || null;

  const activePipeline = uploadResult || probeResult?.pipeline_analysis || (data?.recent_predictions || []).slice(-1)[0] || null;
  const horizonForecast = (activePipeline?.forecast_horizons || []).find((h) => h.horizon === activeHorizon) || activePipeline?.forecast_horizons?.[0];

  // Build 280-D feature rows for table & heatmap
  const dimensionRows = useMemo(() => {
    return featureNames.map((name, idx) => {
      const grp = groups.find((g) => idx >= g.range[0] && idx < g.range[1])?.id || 'other';
      const obs = latestObservedVec ? Number(latestObservedVec[idx] || 0) : null;
      const pred = predictedVec ? Number(predictedVec[idx] || 0) : null;
      const delta = deltaVec ? Number(deltaVec[idx] || 0) : obs !== null && pred !== null ? pred - obs : null;
      return {
        index: idx,
        name,
        group: grp,
        observed: obs,
        predicted: pred,
        delta,
        absDelta: delta !== null ? Math.abs(delta) : obs !== null ? Math.abs(obs) : 0,
      };
    });
  }, [featureNames, groups, latestObservedVec, predictedVec, deltaVec]);

  const filteredDimensions = useMemo(() => {
    if (activeGroup === 'all') return dimensionRows;
    return dimensionRows.filter((d) => d.group === activeGroup);
  }, [dimensionRows, activeGroup]);

  // Top 20 features for Predicted vs Observed chart
  const predVsObsSeries = useMemo(() => {
    if (!latestObservedVec || !predictedVec) return [];
    return [...filteredDimensions]
      .sort((a, b) => b.absDelta - a.absDelta)
      .slice(0, 20)
      .map((d) => ({
        label: d.name.slice(0, 12),
        observed: d.observed ?? 0,
        predicted: d.predicted ?? 0,
      }));
  }, [filteredDimensions, latestObservedVec, predictedVec]);

  const heatmapCells = useMemo(() => {
    if (!latestObservedVec) return [];
    return filteredDimensions.map((d) => ({
      index: d.index,
      name: d.name,
      value: deltaVec ? d.absDelta : d.observed ?? 0,
    }));
  }, [filteredDimensions, latestObservedVec, deltaVec]);

  const fmtNum = (val, digits = 4) => {
    if (val === null || val === undefined || val === '' || Number.isNaN(Number(val))) return 'N/A';
    return Number(val).toFixed(digits);
  };

  // Historical + Phase 4.1 Benchmark comparisons
  const testSummary = data?.benchmarks?.world_model_test_summary?.results_by_horizon || {};
  const p29Summary = data?.benchmarks?.phase29_forecast_metrics?.horizons || {};
  const p12Summary = data?.benchmarks?.phase12_candidate_comparison?.known_test_summary || {};
  const p41 = data?.phase4_1 || {};
  const p41Models = p41.model_comparison || [];
  const p41Horizons = p41.horizon_metrics || [];
  const p41Groups = p41.feature_group_evaluation || [];
  const p41TopFeats = p41.top_features_comparison || [];
  const p41Detection = p41.downstream_detection || [];
  const p41PromoMatrix = p41.promotion_eligibility || [];
  const p41RegistryModels = p41.model_registry?.models || [];
  const p41OptRows = p41.inference_optimization || [];
  const p41ShadowBench = p41.shadow_benchmark || {};
  const p41ShadowSamples = p41.shadow_raw_samples || [];
  const liveShadow = data?.shadow_telemetry || {};
  const shadowStats = liveShadow?.stats || {};

  const horizonBenchBars = p41Models.length > 0
    ? p41Models.slice(0, 7).map((m, idx) => ({
        label: (m.model_id || '').replace(/_/g, ' ').slice(0, 16),
        value: Number(m.z_mae || 0),
        color: idx === 0 ? '#2563eb' : idx === 1 ? '#059669' : '#64748b',
      }))
    : [1, 3, 5].map((k) => ({
        label: `k=${k} Prod WM`,
        value: Number(testSummary[`k_${k}`]?.world_model?.mae ?? 0),
        color: '#2563eb',
      }));

  const groupBars = p41Groups.map((g) => ({
    label: `${g.feature_group} (${g.feature_count}d)`,
    value: Number(g.cand_vs_prod_pct || 0),
    color: Number(g.cand_vs_prod_pct || 0) >= 0 ? '#2563eb' : '#d97706',
  }));

  const comparisonRows = [1, 3, 5].flatMap((k) => {
    const t = testSummary[`k_${k}`] || {};
    const p29 = p29Summary[`k_${k}`] || {};
    const p12 = p12Summary[`k_${k}`] || {};
    return [
      {
        horizon: `k=${k}`,
        model: 'Production StateResidualDynamicsModel (best_model.pt)',
        dataset: 'Internal Holdout / Phase 2.9 Eval',
        mae_internal: t.world_model?.mae ? Number(t.world_model.mae).toFixed(4) : 'N/A',
        mae_phase29: p29.production_mae ? Number(p29.production_mae).toFixed(4) : 'N/A',
        status: 'ACTIVE_PRODUCTION',
      },
      {
        horizon: `k=${k}`,
        model: 'Persistence Baseline (S_t -> S_t)',
        dataset: 'Phase 2.9 Holdout',
        mae_internal: t.persistence_baseline?.mae ? Number(t.persistence_baseline.mae).toFixed(4) : 'N/A',
        mae_phase29: p29.persistence_mae ? Number(p29.persistence_mae).toFixed(4) : 'N/A',
        status: 'BASELINE',
      },
      {
        horizon: `k=${k}`,
        model: 'Candidate C (TemporalContextResidualModel)',
        dataset: 'CIC-IDS2017 Phase 2.9',
        mae_internal: p12.gru_att_mae ? `GRU-Attn: ${Number(p12.gru_att_mae).toFixed(4)}` : 'N/A',
        mae_phase29: p29.candidate_mae ? Number(p29.candidate_mae).toFixed(4) : 'N/A',
        status: 'SHADOW_EVALUATION',
      },
    ];
  });

  const riskTrajData = (activePipeline?.forecast_horizons || []).map((fh) => ({
    label: `k=${fh.horizon}`,
    risk: fh.risk_estimate?.risk_score ?? 0,
    infiltration: fh.risk_estimate?.infiltration_score ?? 0,
  }));

  const attrBars = (horizonForecast?.explanation?.top_features || []).map((f) => ({
    label: f.feature_name || `dim_${f.feature_index}`,
    value: Math.abs(Number(f.delta ?? f.abs_delta ?? 0)),
    color: Number(f.delta ?? 0) >= 0 ? '#2563eb' : '#d97706',
  }));

  const dimCols = [
    { key: 'index', label: '#', render: (r) => <span className="font-mono text-slate-400">{r.index}</span> },
    { key: 'name', label: '280-D Feature Name', render: (r) => <span className="font-mono text-slate-900">{r.name}</span> },
    { key: 'group', label: 'Group', render: (r) => <Badge tone="neutral">{r.group}</Badge> },
    {
      key: 'observed',
      label: 'Observed S_t',
      render: (r) => <span className="font-mono tabular-nums">{r.observed !== null ? r.observed.toFixed(4) : '—'}</span>,
    },
    {
      key: 'predicted',
      label: `Predicted Ŝ_{t+${activeHorizon}}`,
      render: (r) => <span className="font-mono tabular-nums">{r.predicted !== null ? r.predicted.toFixed(4) : '—'}</span>,
    },
    {
      key: 'delta',
      label: 'State Delta ΔS',
      render: (r) => (
        <span className={`font-mono tabular-nums ${r.delta > 0 ? 'text-blue-700' : r.delta < 0 ? 'text-amber-700' : 'text-slate-400'}`}>
          {r.delta !== null ? (r.delta >= 0 ? `+${r.delta.toFixed(4)}` : r.delta.toFixed(4)) : '—'}
        </span>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">World Model</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            280-D continuous network state dynamics, Phase 4.1 scientific validation (105,645 Protocol A pairs), isolated shadow telemetry, and promotion governance.
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <div className="flex items-center rounded-lg border border-slate-200 bg-white p-0.5">
            {[1, 3, 5].map((k) => (
              <button
                key={k}
                type="button"
                onClick={() => setActiveHorizon(k)}
                className={`px-2.5 py-1 rounded-md text-xs font-mono font-medium transition-colors ${
                  activeHorizon === k ? 'bg-blue-600 text-white' : 'text-slate-600 hover:bg-slate-50'
                }`}
              >
                k={k}
              </button>
            ))}
          </div>

          <Button
            variant="primary"
            size="sm"
            disabled={probing || !latestObservedVec}
            title={!latestObservedVec ? 'Start Traffic Replay or upload PCAP/CSV first' : 'Run inference on latest observed 280-D state'}
            onClick={handleRunProbe}
          >
            <Play size={13} /> {probing ? 'Inferring...' : 'Probe Latest Stream State'}
          </Button>

          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-xs font-medium text-slate-700 cursor-pointer shadow-card">
            <Upload size={13} /> {uploading ? 'Analyzing...' : 'Analyze PCAP / CSV'}
            <input type="file" accept=".pcap,.pcapng,.cap,.csv" onChange={handleFileUpload} className="hidden" />
          </label>

          <Button variant="secondary" size="sm" onClick={loadWorldModel}>
            <RefreshCw size={13} />
          </Button>
        </div>
      </div>

      <ErrorBanner error={error || probeError} onRetry={loadWorldModel} />

      {loading && !data ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </div>
          <SkeletonTable rows={8} />
        </div>
      ) : (
      <>
      <NoticeBanner tone="amber" icon={AlertTriangle} title="Scientific Governance & Claim Boundaries (Phase 4.1)">
        Active checkpoint: <code>artifacts/world_model/best_model.pt</code> (SHA-256:{' '}
        <code>{data?.model_info?.sha256?.slice(0, 14)}...</code>). Recommendation:{' '}
        <strong>{data?.candidate_c_governance?.phase41_recommendation || 'B: CONTINUE SHADOW EVALUATION (DO NOT PROMOTE)'}</strong> — Candidate C remains{' '}
        <strong>SHADOW ONLY / NOT PROMOTED</strong>. Pre-attack advance warning (TTD &lt; 0) is <strong>NOT ESTABLISHED</strong>.
      </NoticeBanner>

      {/* Top KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard
          label="State Dimension"
          value={`${data?.state_schema?.dimension ?? 280}-D`}
          subtext={`Schema v${data?.state_schema?.version ?? '1.0.0'} • 5 Feature Groups`}
          icon={Layers}
          tone="blue"
        />
        <KpiCard
          label={`Horizon k=${activeHorizon} Risk Score`}
          value={horizonForecast ? Number(horizonForecast.risk_estimate?.risk_score || 0).toFixed(4) : '—'}
          subtext={horizonForecast ? `Stage: ${horizonForecast.attack_stage?.stage}` : 'Probe or upload telemetry to compute'}
          icon={Cpu}
          tone="amber"
        />
        <KpiCard
          label="Delta Norm ||Ŝ - S||"
          value={horizonForecast ? Number(horizonForecast.predicted_delta_norm || 0).toFixed(4) : '—'}
          subtext={horizonForecast ? `State Norm: ${Number(horizonForecast.predicted_state_norm || 0).toFixed(2)}` : 'PyTorch WorldModelInference'}
          icon={Cpu}
          tone="slate"
        />
        <KpiCard
          label="Candidate C Governance"
          value="SHADOW ONLY"
          subtext="Protocol C Precision/ROC-AUC below gate"
          icon={Info}
          tone="slate"
        />
      </div>

      <Tabs
        activeTab={tab}
        onChange={setTab}
        tabs={[
          { id: 'overview', label: 'Overview' },
          { id: 'state_explorer', label: 'State Explorer' },
          { id: 'residuals', label: 'Forecast Explorer' },
          { id: 'benchmarks', label: 'Model Comparison' },
          { id: 'feature_analysis', label: 'Feature Analysis' },
          { id: 'shadow_evaluation', label: 'Shadow Evaluation' },
          { id: 'model_governance', label: 'Model Governance' },
          { id: 'pre_onset_research', label: 'Pre-Onset Validation (P4.3)', badge: 'RESEARCH' },
          { id: 'shadow_registry_p65', label: 'Research Registry & Multi-Horizon (P6.5)', badge: 'P6.5' },
          { id: 'candidate_g', label: 'Candidate G Multi-Domain Research', badge: 'RESEARCH_ONLY' },
        ]}
      />

      {tab === 'overview' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader
                title="Active Production vs Shadow Model Summary"
                subtitle="Bit-identical frozen checkpoints verified before & after Phase 4.1 optimization"
                icon={Cpu}
              />
              <div className="space-y-2.5 text-xs">
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">Production: StateResidualDynamicsModel</span>
                    <StatusBadge status="ACTIVE_PRODUCTION" />
                  </div>
                  <div className="mt-1 text-slate-600">Protocol A Z-MAE: <strong>0.2937</strong> • Botnet FPR: <strong>0.62%</strong></div>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-500 break-all">SHA-256: {data?.model_info?.sha256 || 'N/A'}</div>
                </div>
                <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">Candidate C: TemporalContextResidualModel</span>
                    <StatusBadge status="SHADOW_EVALUATION" />
                  </div>
                  <div className="mt-1 text-slate-600">Protocol A Z-MAE: <strong>0.2354 (+19.85%)</strong> • Botnet ROC-AUC: <strong>0.5604 (&lt;0.70 gate)</strong></div>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-500 break-all">SHA-256: {data?.candidate_c_governance?.sha256 || 'N/A'}</div>
                </div>
              </div>
            </Card>
            <Card>
              <CardHeader
                title="Inference Optimization & Throughput Gains (CPU)"
                subtitle="Measured numerical invariance max_abs_diff = 0.000e+00 (< 1e-5)"
              />
              <DataTable
                searchable={false}
                pageSize={7}
                rows={p41OptRows.filter((r) => ['cold_start_ms', 'encoder_window_mean_ms', 'pipeline_prod_k135_mean_ms', 'pipeline_prod_throughput'].includes(r.metric))}
                rowKey={(r) => r.metric}
                columns={[
                  { key: 'metric', label: 'Metric', render: (r) => <span className="font-mono text-[11px]">{r.metric}</span> },
                  { key: 'before', label: 'Before', render: (r) => <span className="tabular-nums">{r.before} {r.unit}</span> },
                  { key: 'after', label: 'After', render: (r) => <strong className="tabular-nums text-blue-700">{r.after} {r.unit}</strong> },
                  { key: 'pct_change', label: '% Change', render: (r) => <span className="tabular-nums">{Number(r.pct_change) >= 0 ? `+${r.pct_change}%` : `${r.pct_change}%`}</span> },
                ]}
              />
            </Card>
          </div>
        </div>
      )}

      {tab === 'state_explorer' && (
        <div className="space-y-4">
          <Card>
            <CardHeader
              title="280-D Architectural Groups"
              subtitle="Filter both the residual heatmap and dimension table by feature group"
              icon={Layers}
              action={
                <div className="flex flex-wrap gap-1">
                  <button
                    type="button"
                    onClick={() => setActiveGroup('all')}
                    className={`px-2 py-1 rounded-md text-[11px] font-medium border ${
                      activeGroup === 'all' ? 'bg-blue-600 text-white border-blue-600' : 'bg-white text-slate-600 border-slate-200'
                    }`}
                  >
                    All (280)
                  </button>
                  {groups.map((g) => (
                    <button
                      key={g.id}
                      type="button"
                      onClick={() => setActiveGroup(g.id)}
                      className={`px-2 py-1 rounded-md text-[11px] font-medium border ${
                        activeGroup === g.id ? 'bg-blue-600 text-white border-blue-600' : 'bg-white text-slate-600 border-slate-200'
                      }`}
                    >
                      {g.id} ({g.dim})
                    </button>
                  ))}
                </div>
              }
            />
            {heatmapCells.length > 0 ? (
              <MatrixHeatmap
                cells={heatmapCells}
                valueLabel={deltaVec ? `|ΔS| (k=${activeHorizon})` : 'Observed S_t'}
              />
            ) : (
              <EmptyState
                title="No Observed 280-D State Vector in Memory"
                description="Run a PCAP replay in Traffic Replay Studio and click 'Probe Latest Stream State', or upload a PCAP/CSV telemetry file above."
                action={
                  <Button variant="secondary" size="sm" onClick={() => onNavigate('traffic_replay')}>
                    Go to Traffic Replay Studio
                  </Button>
                }
              />
            )}
          </Card>

          <Card>
            <CardHeader
              title={`Feature Schema & Live Values (${filteredDimensions.length} dimensions)`}
              subtitle="Exact STATE_FEATURE_NAMES from src/shield_rca/network_state/state_schema.py"
            />
            <DataTable
              columns={dimCols}
              rows={filteredDimensions}
              rowKey={(r) => r.index}
              initialSortKey="index"
              initialSortDir="asc"
              pageSize={12}
              searchPlaceholder="Search feature name (e.g., syn_flag, macro, flow_bytes)..."
            />
          </Card>
        </div>
      )}

      {tab === 'residuals' && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          <Card className="lg:col-span-7">
            <CardHeader
              title={`Predicted (Ŝ_{t+${activeHorizon}}) vs Observed (S_t)`}
              subtitle="Top 20 highest-delta dimensions from genuine PyTorch WorldModelInference"
            />
            <MultiLineChart
              data={predVsObsSeries}
              series={[
                { key: 'observed', label: 'Observed S_t', color: '#059669' },
                { key: 'predicted', label: `Predicted Ŝ (k=${activeHorizon})`, color: '#2563eb' },
              ]}
              emptyText="Click 'Probe Latest Stream State' after running Traffic Replay to inspect real Observed vs Predicted dimension vectors."
            />
          </Card>

          <Card className="lg:col-span-5">
            <CardHeader
              title="Multi-Horizon Risk Trajectory (k=1, 3, 5)"
              subtitle="Bounded predictive risk & infiltration drift across horizons"
            />
            <MultiLineChart
              data={riskTrajData}
              yDomain={[0, 1]}
              series={[
                { key: 'risk', label: 'Risk Score', color: '#dc2626' },
                { key: 'infiltration', label: 'Infiltration Drift', color: '#d97706' },
              ]}
              emptyText="Run a probe or PCAP/CSV prediction to visualize horizon risk trajectory."
            />
          </Card>

          <Card className="lg:col-span-12">
            <CardHeader
              title="State Delta Attribution (Top Feature Drivers)"
              subtitle={horizonForecast?.explanation?.summary_text || 'Honest State Delta Attribution (explicitly not SHAP)'}
            />
            <HorizontalBarList items={attrBars} maxItems={10} />
          </Card>
        </div>
      )}

      {tab === 'benchmarks' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <Card className="lg:col-span-5">
              <CardHeader
                title="Phase 4.1 7-Model Z-MAE Comparison"
                subtitle="105,645 held-out CIC-IDS2017 Protocol A forecast pairs (lower = better)"
              />
              <VerticalBarChart data={horizonBenchBars} />
            </Card>
            <Card className="lg:col-span-7">
              <CardHeader
                title="7-Model Benchmark & Moving-Block Bootstrap Results"
                subtitle="Dataset: CIC-IDS2017 Protocol A • Holm-Bonferroni p = 0.0150 across all 15 tests"
              />
              <DataTable
                searchable={false}
                pageSize={7}
                rows={p41Models}
                rowKey={(r) => r.model_id}
                columns={[
                  { key: 'model_label', label: 'Model Architecture', render: (r) => <span className="font-medium text-slate-900">{r.model_label}</span> },
                  { key: 'z_mae', label: 'Z-MAE', render: (r) => <strong className="tabular-nums">{fmtNum(r.z_mae, 4)}</strong> },
                  { key: 'z_rmse', label: 'Z-RMSE', render: (r) => <span className="tabular-nums">{fmtNum(r.z_rmse, 4)}</span> },
                  { key: 'raw_physical_mae', label: 'Raw Physical MAE', render: (r) => <span className="tabular-nums">{fmtNum(r.raw_physical_mae, 1)}</span> },
                  { key: 'improvement_vs_prod_pct', label: 'vs Prod', render: (r) => <span className="tabular-nums">{fmtNum(r.improvement_vs_prod_pct, 2)}%</span> },
                ]}
              />
            </Card>
          </div>

          <Card>
            <CardHeader
              title="Horizon-Wise Forecast Breakdown (k=1, 3, 5)"
              subtitle="Per-horizon accuracy across all evaluated temporal models & historical baselines"
            />
            <DataTable
              searchable={false}
              pageSize={10}
              rows={p41Horizons.length > 0 ? p41Horizons : comparisonRows}
              rowKey={(r, i) => `${r.model_id || r.model}-${r.horizon_steps ?? r.horizon}-${i}`}
              columns={p41Horizons.length > 0 ? [
                { key: 'model_id', label: 'Model', render: (r) => <span className="font-mono text-[11px]">{r.model_id}</span> },
                { key: 'horizon_steps', label: 'Horizon', render: (r) => <Badge tone="blue">k={r.horizon_steps}</Badge> },
                { key: 'num_pairs', label: 'Pairs', render: (r) => <span className="tabular-nums">{r.num_pairs}</span> },
                { key: 'z_mae', label: 'Z-MAE', render: (r) => <span className="tabular-nums font-semibold">{fmtNum(r.z_mae, 4)}</span> },
                { key: 'z_mse', label: 'Z-MSE', render: (r) => <span className="tabular-nums">{fmtNum(r.z_mse, 4)}</span> },
                { key: 'z_rmse', label: 'Z-RMSE', render: (r) => <span className="tabular-nums">{fmtNum(r.z_rmse, 4)}</span> },
              ] : [
                { key: 'horizon', label: 'Horizon' },
                { key: 'model', label: 'Model Architecture' },
                { key: 'mae_internal', label: 'Known/Internal MAE' },
                { key: 'mae_phase29', label: 'Phase 2.9 MAE' },
                { key: 'status', label: 'Governance', render: (r) => <StatusBadge status={r.status} /> },
              ]}
            />
          </Card>
        </div>
      )}

      {tab === 'feature_analysis' && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
            <Card className="lg:col-span-5">
              <CardHeader
                title="Candidate C Improvement by 280-D Feature Group"
                subtitle="% Z-MAE reduction vs Production World Model (Protocol A)"
              />
              <HorizontalBarList items={groupBars} maxItems={5} />
            </Card>
            <Card className="lg:col-span-7">
              <CardHeader
                title="Feature Group Error Evaluation"
                subtitle="Mean normalized error across Continuous (150), Flags (48), Shape (66), Endpoints (6), Macro (10)"
              />
              <DataTable
                searchable={false}
                pageSize={5}
                rows={p41Groups}
                rowKey={(r, i) => `${r.feature_group}-${i}`}
                columns={[
                  { key: 'feature_group', label: 'Group', render: (r) => <Badge tone="blue">{r.feature_group}</Badge> },
                  { key: 'feature_count', label: 'Dims' },
                  { key: 'production_mae', label: 'Prod Z-MAE', render: (r) => <span className="tabular-nums">{fmtNum(r.production_mae, 4)}</span> },
                  { key: 'persistence_mae', label: 'Pers Z-MAE', render: (r) => <span className="tabular-nums">{fmtNum(r.persistence_mae, 4)}</span> },
                  { key: 'candidate_c_mae', label: 'Cand C Z-MAE', render: (r) => <strong className="tabular-nums text-blue-700">{fmtNum(r.candidate_c_mae, 4)}</strong> },
                  { key: 'cand_vs_prod_pct', label: 'vs Prod', render: (r) => <span className="tabular-nums">{fmtNum(r.cand_vs_prod_pct, 2)}%</span> },
                ]}
              />
            </Card>
          </div>
          <Card>
            <CardHeader
              title="Top Improved Features Across 280 Dimensions"
              subtitle="Highest normalized error reduction % dimensions (Protocol A k=1,3,5 pooled)"
            />
            <DataTable
              pageSize={10}
              rows={p41TopFeats}
              rowKey={(r, i) => `${r.index}-${r.feature_name}-${i}`}
              columns={[
                { key: 'index', label: 'Dim #' },
                { key: 'feature_name', label: 'Feature Name', render: (r) => <span className="font-mono text-[11px]">{r.feature_name}</span> },
                { key: 'group', label: 'Group', render: (r) => <Badge tone="neutral">{r.group}</Badge> },
                { key: 'production_mae', label: 'Prod Z-MAE', render: (r) => <span className="tabular-nums">{fmtNum(r.production_mae, 4)}</span> },
                { key: 'candidate_c_mae', label: 'Cand C Z-MAE', render: (r) => <span className="tabular-nums font-semibold">{fmtNum(r.candidate_c_mae, 4)}</span> },
                { key: 'cand_vs_prod_imp_pct', label: 'Gain vs Prod', render: (r) => <span className="tabular-nums text-emerald-700">+{fmtNum(r.cand_vs_prod_imp_pct, 2)}%</span> },
              ]}
            />
          </Card>
        </div>
      )}

      {tab === 'shadow_evaluation' && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <KpiCard label="Shadow Stream Observer" value={liveShadow.enabled ? 'ENABLED' : 'DISABLED'} subtext="Default disabled unless enabled offline" icon={Cpu} tone="slate" />
            <KpiCard label="Queue Occupancy / Drops" value={`${shadowStats.queue_depth ?? 0} / ${shadowStats.dropped_evaluations ?? 0}`} subtext={`Delayed: ${shadowStats.delayed_evaluations ?? 0}`} icon={Info} tone="blue" />
            <KpiCard label="Async Benchmark Overhead" value={p41ShadowBench.async_enqueue_overhead_pct !== undefined ? `+${p41ShadowBench.async_enqueue_overhead_pct}%` : 'N/A'} subtext={`vs Sync Shadow: +${p41ShadowBench.sync_overhead_pct ?? 'N/A'}%`} icon={Cpu} tone="amber" />
            <KpiCard label="Trigger Divergence" value="0 / 100" subtext="Strict isolation preserved" icon={Info} tone="emerald" />
          </div>
          <Card>
            <CardHeader
              title="Paired Shadow Evaluation Samples (Candidate C vs Production)"
              subtitle="Status: EXPERIMENTAL / NOT PROMOTED — Read-only replay comparison samples"
            />
            <DataTable
              pageSize={10}
              rows={p41ShadowSamples}
              rowKey={(r, i) => `${r.step_idx}-${r.horizon}-${i}`}
              columns={[
                { key: 'step_idx', label: 'Step' },
                { key: 'horizon', label: 'Horizon', render: (r) => <Badge tone="blue">k={r.horizon}</Badge> },
                { key: 'prod_predicted_state_norm', label: 'Prod ||Ŝ||', render: (r) => <span className="tabular-nums">{fmtNum(r.prod_predicted_state_norm, 2)}</span> },
                { key: 'cand_predicted_state_norm', label: 'Cand ||ẑ||', render: (r) => <span className="tabular-nums">{fmtNum(r.cand_predicted_state_norm, 2)}</span> },
                { key: 'cand_scaled_residual_l1', label: 'Cand L1 Res', render: (r) => <span className="tabular-nums">{fmtNum(r.cand_scaled_residual_l1, 4)}</span> },
                { key: 'prod_risk_score', label: 'Prod Risk', render: (r) => <span className="tabular-nums">{fmtNum(r.prod_risk_score, 4)}</span> },
                { key: 'primary_trigger_decision', label: 'Primary Trigger', render: (r) => <StatusBadge status={r.primary_trigger_decision || 'NO_TRIGGER'} /> },
              ]}
            />
          </Card>
        </div>
      )}

      {tab === 'model_governance' && (
        <div className="space-y-4">
          <NoticeBanner tone="amber" icon={AlertTriangle} title="Governance Policy: Read-Only Registry & Manual Promotion Lock">
            Automatic promotion and UI one-click promotion are intentionally disabled. Rollbacks require verified sandbox validation and offline maintenance staging.
          </NoticeBanner>
          <Card>
            <CardHeader
              title="Registered World Model Inventory (MODEL_REGISTRY.json)"
              subtitle="Authoritative lifecycle tracking for Production, Candidate C Shadow, and retired baselines"
            />
            <DataTable
              pageSize={8}
              rows={p41RegistryModels}
              rowKey={(r) => r.model_id}
              columns={[
                { key: 'display_name', label: 'Model', render: (r) => <span className="font-medium text-slate-900">{r.display_name}</span> },
                { key: 'status', label: 'Lifecycle Status', render: (r) => <StatusBadge status={r.status} /> },
                { key: 'training_dataset', label: 'Training Dataset' },
                { key: 'checkpoint_sha256', label: 'Checkpoint SHA-256', render: (r) => <span className="font-mono text-[11px]">{r.checkpoint_sha256 ? `${r.checkpoint_sha256.slice(0, 14)}...` : 'N/A'}</span> },
                { key: 'notes', label: 'Governance Notes' },
              ]}
            />
          </Card>
          <Card>
            <CardHeader
              title="Pre-Registered Promotion Gate Evaluation Matrix"
              subtitle="Candidate C passes forecasting significance (G1, G2, G7) but fails downstream security detection gates (G3–G5)"
            />
            <DataTable
              searchable={false}
              pageSize={8}
              rows={p41PromoMatrix}
              rowKey={(r) => r.gate_id}
              columns={[
                { key: 'gate_id', label: 'Gate', render: (r) => <span className="font-mono text-[11px]">{r.gate_id}</span> },
                { key: 'pre_registered_criterion', label: 'Criterion' },
                { key: 'observed_evidence', label: 'Observed Evidence' },
                { key: 'verdict', label: 'Verdict', render: (r) => <StatusBadge status={r.verdict} /> },
                { key: 'rationale', label: 'Rationale' },
              ]}
            />
          </Card>
          <Card>
            <CardHeader
              title="Protocol C Detection Gate Breakdown"
              subtitle="Thursday Infiltration & Friday Morning Botnet under strict Validation-Calibrated 99p vs Fixed 0.50"
            />
            <DataTable
              searchable={false}
              pageSize={8}
              rows={p41Detection}
              rowKey={(r, i) => `${r.session}-${r.model}-${r.threshold_protocol}-${i}`}
              columns={[
                { key: 'session', label: 'Session' },
                { key: 'model', label: 'Model' },
                { key: 'threshold_protocol', label: 'Threshold Protocol' },
                { key: 'roc_auc', label: 'ROC-AUC', render: (r) => <span className="tabular-nums font-semibold">{fmtNum(r.roc_auc, 4)}</span> },
                { key: 'precision', label: 'Precision', render: (r) => <span className="tabular-nums">{fmtNum(Number(r.precision) * 100, 2)}%</span> },
                { key: 'recall', label: 'Recall', render: (r) => <span className="tabular-nums">{fmtNum(Number(r.recall) * 100, 2)}%</span> },
                { key: 'fpr', label: 'FPR', render: (r) => <span className="tabular-nums">{fmtNum(Number(r.fpr) * 100, 2)}%</span> },
              ]}
            />
          </Card>
        </div>
      )}

      {tab === 'pre_onset_research' && (
        <div className="space-y-4">
          <NoticeBanner tone="amber" icon={AlertTriangle} title="EXPERIMENTAL / RESEARCH ONLY — Phase 4.3 Pre-Onset State Trajectory & Event Validation">
            Distinguishes stable pre-onset state forecasting, pre-onset attack transition transitions, and active post-onset detection. Candidate C remains UNPROMOTED and experimental outputs have ZERO CyberHeal trigger authority.
          </NoticeBanner>
          <Card>
            <CardHeader
              title="Multi-Dataset Regime-Decomposed State Forecasting (Z-MAE)"
              subtitle="CIC-IDS2017 Holdout/Unseen, CSE-CIC-IDS2018 30s Bins & Zero-Shot Transfer (Persistence vs Ridge vs Prod vs Cand C)"
            />
            <DataTable
              pageSize={12}
              rows={researchData?.world_model_forecast_benchmark || []}
              rowKey={(r, i) => `${r.dataset}-${r.slice}-${r.regime}-${r.horizon_k}-${i}`}
              columns={[
                { key: 'dataset', label: 'Dataset' },
                { key: 'slice', label: 'Evaluation Slice' },
                { key: 'regime', label: 'Transition Regime', render: (r) => <Badge tone={String(r.regime).includes('TRANSITION') ? 'amber' : 'blue'}>{r.regime}</Badge> },
                { key: 'horizon_k', label: 'Horizon', render: (r) => <span className="font-mono">k={r.horizon_k}</span> },
                { key: 'num_pairs', label: 'Pairs', render: (r) => <span className="tabular-nums">{r.num_pairs}</span> },
                { key: 'persistence_z_mae', label: 'Persistence MAE', render: (r) => <span className="tabular-nums">{fmtNum(r.persistence_z_mae, 4)}</span> },
                { key: 'production_z_mae', label: 'Prod MAE', render: (r) => <span className="tabular-nums">{fmtNum(r.production_z_mae, 4)}</span> },
                { key: 'candidate_c_z_mae', label: 'Cand C MAE', render: (r) => <strong className="tabular-nums text-blue-700">{fmtNum(r.candidate_c_z_mae, 4)}</strong> },
                { key: 'cand_vs_pers_gain_pct', label: 'vs Pers', render: (r) => <span className="tabular-nums">{fmtNum(r.cand_vs_pers_gain_pct, 1)}%</span> },
              ]}
            />
          </Card>
          <Card>
            <CardHeader
              title="Ex-Ante Future Attack Event Prediction Summary (Pre-Onset vs Ongoing AUC)"
              subtitle="Matched strictly causal evaluation on current-benign pre-onset windows prior to attack onset"
            />
            <DataTable
              pageSize={10}
              rows={(researchData?.future_event_prediction || []).filter((r) => ['k=5_win', 'H=300s'].includes(r.horizon))}
              rowKey={(r, i) => `${r.benchmark}-${r.eval_slice}-${r.model}-${i}`}
              columns={[
                { key: 'benchmark', label: 'Dataset' },
                { key: 'eval_slice', label: 'Split' },
                { key: 'horizon', label: 'Horizon' },
                { key: 'model', label: 'Predictor / Baseline' },
                { key: 'pre_onset_roc_auc', label: 'Pre-Onset ROC-AUC', render: (r) => <strong className="tabular-nums text-blue-700">{r.pre_onset_roc_auc !== null && r.pre_onset_roc_auc !== undefined ? fmtNum(r.pre_onset_roc_auc, 4) : 'N/A'}</strong> },
                { key: 'pre_onset_pr_auc', label: 'Pre-Onset PR-AUC', render: (r) => <span className="tabular-nums">{r.pre_onset_pr_auc !== null && r.pre_onset_pr_auc !== undefined ? fmtNum(r.pre_onset_pr_auc, 4) : 'N/A'}</span> },
                { key: 'comparative_ongoing_detection_roc_auc', label: 'Ongoing Post-Onset AUC', render: (r) => <span className="tabular-nums text-slate-500">{r.comparative_ongoing_detection_roc_auc !== null && r.comparative_ongoing_detection_roc_auc !== undefined ? fmtNum(r.comparative_ongoing_detection_roc_auc, 4) : 'N/A'}</span> },
              ]}
            />
          </Card>
        </div>
      )}

      {tab === 'shadow_registry_p65' && (
        <ResearchRegistryAndFusionTab refreshSignal={refreshSignal} />
      )}
      {tab === 'candidate_g' && (
        <CandidateGResearchPanel refreshSignal={refreshSignal} />
      )}
      </>
      )}
    </div>
  );
}
