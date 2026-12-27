import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  CheckCircle2,
  Clock,
  Database,
  Network,
  Radar,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  XCircle,
} from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  InfoTooltip,
  KpiCard,
  NoticeBanner,
  SeverityBadge,
  SkeletonCard,
  SkeletonTable,
  StatusBadge,
  Tabs,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { ShadowThreatEvidenceTab } from '../components/ShadowIntelligencePanels';
import { apiFetch, formatRelativeTime, formatTimestamp } from '../utils/api';

const SIGNAL_META = [
  { key: 'SIGNAL_A_WORLD_MODEL', title: 'Signal A: World Model Predictive Anomaly', icon: Activity, color: 'text-blue-600', tooltip: 'Uncalibrated forecasting residual indicator across k=1,3,5' },
  { key: 'SIGNAL_B_SENTINEL', title: 'Signal B: Sentinel Rule & Signature', icon: ShieldAlert, color: 'text-red-600', tooltip: 'Signature/rule-based detector confidence & provenance' },
  { key: 'SIGNAL_C_TEMPORAL_PROGRESSION', title: 'Signal C: Temporal Progression', icon: Clock, color: 'text-amber-600', tooltip: 'Multi-window persistence and acceleration tracking' },
  { key: 'SIGNAL_D_NETWORK_BEHAVIOUR', title: 'Signal D: Network Behaviour', icon: Network, color: 'text-indigo-600', tooltip: 'SYN/ACK ratio, flow rate, fan-out & port anomalies' },
  { key: 'SIGNAL_E_THREAT_INTEL', title: 'Signal E: Threat Intelligence (IOCs)', icon: Database, color: 'text-emerald-600', tooltip: 'Local/offline IOC store match with TTL expiry checks' },
  { key: 'SIGNAL_F_ASSET_CONTEXT', title: 'Signal F: Endpoint & Asset Context', icon: ShieldCheck, color: 'text-cyan-600', tooltip: 'Asset criticality, role, allowlists & active maintenance windows' },
];

export default function ThreatIntelligencePage({ initialTargetIp, onNavigate, refreshSignal }) {
  const [health, setHealth] = useState(null);
  const [cases, setCases] = useState([]);
  const [iocs, setIocs] = useState([]);
  const [selectedCase, setSelectedCase] = useState(null);
  const [assessment, setAssessment] = useState(null);
  const [targetQuery, setTargetQuery] = useState(initialTargetIp || '192.168.10.15');
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('correlation');
  const [researchWarnings, setResearchWarnings] = useState(null);
  const [researchEvents, setResearchEvents] = useState([]);
  const [researchAblations, setResearchAblations] = useState([]);

  useEffect(() => {
    if (initialTargetIp) setTargetQuery(initialTargetIp);
  }, [initialTargetIp]);

  const loadData = useCallback(async () => {
    try {
      const [h, c, iocList, wRes, evRes, abRes] = await Promise.all([
        apiFetch('/api/v1/correlation/health'),
        apiFetch('/api/v1/correlation/cases?limit=50'),
        apiFetch('/api/v1/correlation/iocs?include_expired=true'),
        apiFetch('/api/v1/research/warnings').catch(() => null),
        apiFetch('/api/v1/research/events?limit=250').catch(() => null),
        apiFetch('/api/v1/research/ablations').catch(() => null),
      ]);
      setHealth(h);
      setCases(c);
      setIocs(iocList);
      if (wRes) setResearchWarnings(wRes);
      if (evRes) setResearchEvents(evRes.events || []);
      if (abRes) setResearchAblations(abRes.forecast_contribution || []);
      if (c.length > 0 && !selectedCase) {
        setSelectedCase(c[0]);
        setAssessment(c[0].latest_assessment);
      }
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [selectedCase]);

  useEffect(() => {
    loadData();
  }, [loadData, refreshSignal]);

  const handleAnalyze = async (e) => {
    e?.preventDefault();
    if (!targetQuery.trim()) return;
    setAnalyzing(true);
    setError(null);
    try {
      const res = await apiFetch('/api/v1/correlation/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          target_ip: targetQuery.trim(),
          observable: targetQuery.trim(),
        }),
      });
      setAssessment(res);
      await loadData();
    } catch (err) {
      setError(err);
    } finally {
      setAnalyzing(false);
    }
  };

  const signals = assessment?.signals || {};

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Threat Intelligence</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            6-Signal corroboration engine, offline IOC store with TTL freshness, asset context contradiction checks, and case classification.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadData}>
          <RefreshCw size={13} /> Refresh
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadData} />

      {loading && !health ? (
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
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard
          label="Engine Status"
          value={health?.status || 'UNKNOWN'}
          subtext={`Window: ${health?.correlation_window_seconds ?? 60}s`}
          icon={Radar}
          tone={['ACTIVE', 'READY', 'ONLINE'].includes(String(health?.status || '').toUpperCase()) ? 'emerald' : 'amber'}
        />
        <KpiCard label="Active Cases" value={health?.total_cases ?? 0} subtext="Multi-signal tracked entities" icon={ShieldAlert} tone="amber" />
        <KpiCard label="Local IOCs" value={health?.total_indicators ?? iocs.length} subtext="Offline ThreatIntelStore" icon={Database} tone="blue" />
        <KpiCard label="Registered Assets" value={health?.total_assets ?? 0} subtext="AssetContextStore profiles" icon={ShieldCheck} tone="slate" />
      </div>

      {/* Query Bar */}
      <Card>
        <form onSubmit={handleAnalyze} className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[240px]">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={targetQuery}
              onChange={(e) => setTargetQuery(e.target.value)}
              placeholder="Enter IP, hostname, or observable (e.g., 192.168.10.15, 205.174.165.73, 147.32.84.165)..."
              className="w-full pl-9 pr-3 py-2 text-xs rounded-lg border border-slate-200 bg-white text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
            />
          </div>
          <Button type="submit" disabled={analyzing}>
            <Radar size={14} /> {analyzing ? 'Correlating...' : 'Analyze Observable'}
          </Button>
          {targetQuery && (
            <Button
              variant="secondary"
              onClick={() => onNavigate('host_intelligence', { hostIp: targetQuery.trim() })}
            >
              Open Host Profile
            </Button>
          )}
        </form>
      </Card>

      <Tabs
        activeTab={tab}
        onChange={setTab}
        tabs={[
          { id: 'correlation', label: '6-Signal Evidence Workspace' },
          { id: 'cases', label: 'Correlated Cases', badge: cases.length },
          { id: 'iocs', label: 'Local IOC Feed', badge: iocs.length },
          { id: 'pre_onset_research', label: 'Pre-Onset Signal Research (P4.3)', badge: researchEvents.length },
          { id: 'shadow_threat_p65', label: 'Shadow Probabilities & Disagreement (P6.5)', badge: 'P6.5' },
        ]}
      />

      {tab === 'correlation' && (
        <div className="space-y-4">
          {assessment ? (
            <>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div className="space-y-1.5 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <SeverityBadge severity={assessment.category} />
                      <span className="font-mono text-xs text-slate-500">Case: {assessment.case_id}</span>
                      <span className="font-mono text-xs font-semibold text-slate-900">Target: {assessment.target_ip}</span>
                      <Badge tone="blue">{assessment.recommended_action}</Badge>
                    </div>
                    <p className="text-sm text-slate-800 leading-relaxed">{assessment.explanation}</p>
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {(assessment.corroborating_signals || []).map((s) => (
                        <Badge key={`c-${s}`} tone="red"><CheckCircle2 size={11} /> Corroborated: {s}</Badge>
                      ))}
                      {(assessment.contradicting_signals || []).map((s) => (
                        <Badge key={`b-${s}`} tone="emerald"><ShieldCheck size={11} /> Benign Context: {s}</Badge>
                      ))}
                      {(assessment.missing_signals || []).map((s) => (
                        <Badge key={`m-${s}`} tone="neutral"><XCircle size={11} /> Missing: {s}</Badge>
                      ))}
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="text-xs text-slate-500">Composite Threat Score</div>
                    <div className="text-2xl font-bold text-slate-900 tabular-nums">
                      {(Number(assessment.composite_threat_score || 0) * 100).toFixed(1)}%
                    </div>
                    <div className="text-xs text-slate-500 tabular-nums">
                      Confidence: {(Number(assessment.confidence || 0) * 100).toFixed(0)}% • {formatRelativeTime(assessment.created_at)}
                    </div>
                  </div>
                </div>
              </Card>

              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
                {SIGNAL_META.map((meta) => {
                  const Icon = meta.icon;
                  const ev = signals[meta.key];
                  return (
                    <Card key={meta.key}>
                      <div className="flex items-start justify-between gap-2 mb-2">
                        <div className="flex items-center gap-2 min-w-0">
                          <Icon size={15} className={meta.color} />
                          <span className="text-xs font-semibold text-slate-900 truncate">
                            {meta.title}
                            <InfoTooltip text={meta.tooltip} />
                          </span>
                        </div>
                        {ev ? (
                          ev.contradicts_threat ? (
                            <Badge tone="blue">Contradicts Threat</Badge>
                          ) : ev.is_anomalous ? (
                            <SeverityBadge severity={ev.severity} />
                          ) : (
                            <StatusBadge status={ev.status} />
                          )
                        ) : (
                          <Badge tone="neutral">NO DATA</Badge>
                        )}
                      </div>
                      {ev ? (
                        <div className="space-y-2 text-xs">
                          <p className="text-slate-600 leading-relaxed">{ev.summary}</p>
                          <div className="pt-2 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                            <span className="font-mono truncate">{ev.provenance}</span>
                            <span className="tabular-nums shrink-0">
                              Score {(Number(ev.score || 0) * 100).toFixed(0)}% • Freshness {formatRelativeTime(ev.timestamp)}
                            </span>
                          </div>
                        </div>
                      ) : (
                        <p className="text-xs text-slate-400">Run observable analysis to populate this signal.</p>
                      )}
                    </Card>
                  );
                })}
              </div>
            </>
          ) : (
            <EmptyState
              icon={Radar}
              title="Analyze an Observable to Inspect 6-Signal Evidence"
              description="Enter an IP address (such as 192.168.10.15 or 205.174.165.73) and click Analyze Observable to execute the offline MultiSignalCorrelationEngine."
            />
          )}
        </div>
      )}

      {tab === 'cases' && (
        <Card>
          <CardHeader title="Correlated Threat Cases" subtitle="Active grouped cases in MultiSignalCorrelationEngine" />
          <DataTable
            rows={cases}
            rowKey={(r) => r.case_id}
            onRowClick={(r) => {
              setSelectedCase(r);
              setAssessment(r.latest_assessment);
              setTargetQuery(r.target_ip);
              setTab('correlation');
            }}
            columns={[
              { key: 'case_id', label: 'Case ID', render: (r) => <span className="font-mono text-blue-700">{r.case_id}</span> },
              { key: 'target_ip', label: 'Target IP', render: (r) => <span className="font-mono font-semibold">{r.target_ip}</span> },
              { key: 'category', label: 'Category', accessor: (r) => r.latest_assessment?.category || 'NORMAL', render: (r) => <SeverityBadge severity={r.latest_assessment?.category || 'NORMAL'} /> },
              { key: 'score', label: 'Composite Score', accessor: (r) => r.latest_assessment?.composite_threat_score || 0, render: (r) => <span className="tabular-nums">{((r.latest_assessment?.composite_threat_score || 0) * 100).toFixed(1)}%</span> },
              { key: 'event_count', label: 'Events', render: (r) => <span className="tabular-nums">{r.event_count}</span> },
              { key: 'last_updated', label: 'Freshness', render: (r) => <span>{formatRelativeTime(r.last_updated)}</span> },
            ]}
          />
        </Card>
      )}

      {tab === 'iocs' && (
        <Card>
          <CardHeader title="Local Offline IOC Repository" subtitle="Seeded & stored indicators from artifacts/threat_intel/phase3_0/local_ioc_feed.json" />
          <DataTable
            rows={iocs}
            rowKey={(r) => r.value}
            onRowClick={(r) => {
              setTargetQuery(r.value);
              setTab('correlation');
            }}
            columns={[
              { key: 'value', label: 'Observable', render: (r) => <span className="font-mono font-semibold text-slate-900">{r.value}</span> },
              { key: 'indicator_type', label: 'Type', render: (r) => <Badge tone="blue">{r.indicator_type}</Badge> },
              { key: 'source', label: 'Feed Source' },
              { key: 'confidence', label: 'Confidence', render: (r) => <span className="tabular-nums">{(Number(r.confidence) * 100).toFixed(0)}%</span> },
              { key: 'tags', label: 'Tags', render: (r) => <div className="flex flex-wrap gap-1">{(r.tags || []).map((t) => <Badge key={t}>{t}</Badge>)}</div> },
              { key: 'expires_at', label: 'Freshness / TTL', render: (r) => <StatusBadge status={r.is_expired ? 'EXPIRED' : 'ACTIVE'} /> },
              { key: 'description', label: 'Context' },
            ]}
          />
        </Card>
      )}

      {tab === 'pre_onset_research' && (
        <div className="space-y-4">
          <NoticeBanner tone="amber" icon={ShieldAlert} title="EXPERIMENTAL / RESEARCH ONLY — Non-Actionable Pre-Onset Corroboration Audit">
            Evaluates whether multi-signal corroboration WITH vs WITHOUT World Model forecasts improves genuine pre-onset prediction before attack flows appear. Never triggers production CyberHeal containment.
          </NoticeBanner>

          <Card>
            <CardHeader
              title="Marginal Contribution of World Model Forecasts (Signal H vs Signal G)"
              subtitle="Paired moving-block bootstrap deltas across matched pre-onset windows (negative-class FPR calibrated strictly on Validation)"
            />
            <DataTable
              pageSize={10}
              rows={researchAblations}
              rowKey={(r, i) => `${r.benchmark}-${r.eval_slice}-${r.horizon}-${r.comparison}-${i}`}
              columns={[
                { key: 'benchmark', label: 'Dataset' },
                { key: 'eval_slice', label: 'Slice' },
                { key: 'horizon', label: 'Horizon' },
                { key: 'comparison', label: 'Ablation Pair' },
                { key: 'n_positives', label: 'Pre-Onset Pos', render: (r) => <span className="tabular-nums">{r.n_positives}</span> },
                { key: 'delta_roc_auc', label: 'Δ ROC-AUC', render: (r) => <span className="tabular-nums font-semibold">{r.delta_roc_auc !== null && r.delta_roc_auc !== undefined ? Number(r.delta_roc_auc).toFixed(4) : 'N/A'}</span> },
                { key: 'delta_pr_auc', label: 'Δ PR-AUC', render: (r) => <span className="tabular-nums">{r.delta_pr_auc !== null && r.delta_pr_auc !== undefined ? Number(r.delta_pr_auc).toFixed(4) : 'N/A'}</span> },
                { key: 'roc_p_value', label: 'Bootstrap p', render: (r) => <span className="tabular-nums">{r.roc_p_value !== null && r.roc_p_value !== undefined ? Number(r.roc_p_value).toFixed(4) : 'N/A'}</span> },
              ]}
            />
          </Card>

          <Card>
            <CardHeader
              title="Causal Attack Event & Onset Registry"
              subtitle="Extracted attack episodes with preceding clean benign observation counts & stage mapping"
            />
            <DataTable
              pageSize={10}
              rows={researchEvents}
              rowKey={(r) => r.event_id}
              columns={[
                { key: 'event_id', label: 'Event ID', render: (r) => <span className="font-mono text-[11px]">{r.event_id}</span> },
                { key: 'dataset', label: 'Dataset' },
                { key: 'attack_family', label: 'Attack Family' },
                { key: 'attack_stage', label: 'Stage', render: (r) => <Badge tone="blue">{r.attack_stage}</Badge> },
                { key: 'split_name', label: 'Split', render: (r) => <Badge tone="neutral">{r.split_name}</Badge> },
                { key: 'preceding_clean_obs', label: 'Clean Pre-Onset Obs', render: (r) => <span className="tabular-nums">{r.preceding_clean_obs}</span> },
                { key: 'time_unit', label: 'Unit' },
              ]}
            />
          </Card>

          {researchWarnings?.evidence_manifest?.cards?.length > 0 && (
            <Card>
              <CardHeader
                title="Representative Pre-Onset Warning Evidence Cards"
                subtitle="Programmatic State Delta Attribution cards (explicitly NOT SHAP)"
              />
              <DataTable
                searchable={false}
                pageSize={5}
                rows={researchWarnings.evidence_manifest.cards}
                rowKey={(r) => r.card_id}
                columns={[
                  { key: 'card_id', label: 'Card ID', render: (r) => <span className="font-mono text-blue-700">{r.card_id}</span> },
                  { key: 'dataset', label: 'Dataset' },
                  { key: 'session_id', label: 'Session' },
                  { key: 'forecast_score', label: 'Score', render: (r) => <span className="tabular-nums">{Number(r.forecast_score).toFixed(4)}</span> },
                  { key: 'calibrated_threshold', label: 'Val Thresh', render: (r) => <span className="tabular-nums">{Number(r.calibrated_threshold).toFixed(4)}</span> },
                  { key: 'lead_time_before_onset', label: 'Lead Time', render: (r) => <span className="tabular-nums">{r.lead_time_before_onset ?? 'N/A'} {r.time_unit}</span> },
                  { key: 'outcome', label: 'Outcome', render: (r) => <StatusBadge status={r.outcome} /> },
                ]}
              />
            </Card>
          )}
        </div>
      )}

      {tab === 'shadow_threat_p65' && (
        <ShadowThreatEvidenceTab refreshSignal={refreshSignal} />
      )}
      </>
      )}
    </div>
  );
}
