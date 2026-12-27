import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Cpu,
  Lock,
  PlayCircle,
  Radar,
  RefreshCw,
  Server,
  ShieldAlert,
  ShieldCheck,
  UserCheck,
  ArrowRight,
} from 'lucide-react';
import {
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  KpiCard,
  NoticeBanner,
  SeverityBadge,
  SkeletonCard,
  SkeletonTable,
  StatusBadge,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { DonutBreakdown, MultiLineChart, VerticalBarChart } from '../components/charts/Charts';
import { ShadowOverviewCard } from '../components/ShadowIntelligencePanels';
import { apiFetch, formatRelativeTime } from '../utils/api';
import { useSettings } from '../context/SettingsContext';

export default function SocOverviewPage({ onNavigate, refreshSignal }) {
  const { settings } = useSettings();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadData = useCallback(async () => {
    try {
      const res = await apiFetch('/api/v1/dashboard/overview');
      setData(res);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
    if (!settings.autoRefreshSeconds) return;
    const id = setInterval(loadData, settings.autoRefreshSeconds * 1000);
    return () => clearInterval(id);
  }, [loadData, settings.autoRefreshSeconds, refreshSignal]);

  if (loading && !data) {
    return (
      <div className="space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-6 gap-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
        <SkeletonTable rows={5} />
      </div>
    );
  }

  const kpis = data?.kpis || {};
  const sev = data?.severity_distribution || {};
  const proto = data?.protocol_distribution || {};
  const trajectory = (data?.forecast_trajectory || []).map((t) => ({
    label: `W${t.index}`,
    risk_k1: t.risk_k1,
    risk_peak: t.risk_peak,
  }));

  const sevSegments = [
    { label: 'CRITICAL', value: sev.CRITICAL || 0, color: '#dc2626' },
    { label: 'HIGH', value: sev.HIGH || 0, color: '#d97706' },
    { label: 'MEDIUM', value: sev.MEDIUM || 0, color: '#2563eb' },
    { label: 'LOW', value: sev.LOW || 0, color: '#059669' },
  ].filter((s) => s.value > 0);

  const protoBars = Object.entries(proto).map(([k, v]) => ({
    label: k,
    value: v,
    color: k === 'TCP' ? '#2563eb' : k === 'UDP' ? '#0891b2' : '#6366f1',
  }));

  const hostCols = [
    {
      key: 'ip',
      label: 'Host / Entity',
      render: (r) => <span className="font-mono font-medium text-slate-900">{r.ip}</span>,
    },
    { key: 'source', label: 'Source' },
    {
      key: 'category',
      label: 'Stage / Category',
      render: (r) => <SeverityBadge severity={r.category} />,
    },
    {
      key: 'risk_score',
      label: 'Score',
      render: (r) => <span className="tabular-nums font-semibold">{Number(r.risk_score).toFixed(3)}</span>,
    },
    {
      key: 'status',
      label: 'State',
      render: (r) => <StatusBadge status={r.status || 'OBSERVED'} />,
    },
  ];

  return (
    <div className="space-y-5">
      {/* Page Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">SOC Overview</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Unified operational security posture, predictive telemetry residuals, and CyberHeal governance.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={loadData}>
            <RefreshCw size={13} /> Refresh
          </Button>
          <Button variant="primary" size="sm" onClick={() => onNavigate('traffic_replay')}>
            <PlayCircle size={13} /> Traffic Replay Studio
          </Button>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadData} />

      <NoticeBanner tone="emerald" icon={Lock} title="SAFE_MODE=True Enforced">
        Offline cybersecurity operations active. Candidate C remains unpromoted in shadow isolation; all remediation actions require Guardian validation and simulate without host mutations.
      </NoticeBanner>

      {/* Top Security KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
        <KpiCard
          label="Active Incidents"
          value={kpis.active_incidents ?? 0}
          subtext={`${kpis.total_incidents ?? 0} total • ${kpis.resolved_incidents ?? 0} resolved`}
          icon={ShieldAlert}
          tone={kpis.active_incidents > 0 ? 'red' : 'emerald'}
          onClick={() => onNavigate('incident_management')}
        />
        <KpiCard
          label="Pending Approvals"
          value={kpis.pending_approvals ?? 0}
          subtext={`${kpis.total_approvals_history ?? 0} total authorization records`}
          icon={UserCheck}
          tone={kpis.pending_approvals > 0 ? 'amber' : 'blue'}
          onClick={() => onNavigate('human_approvals')}
        />
        <KpiCard
          label="Correlation Cases"
          value={kpis.active_correlation_cases ?? 0}
          subtext={`${kpis.active_iocs ?? 0} active IOCs • ${kpis.registered_assets ?? 0} assets`}
          icon={Radar}
          tone="blue"
          onClick={() => onNavigate('threat_intelligence')}
        />
        <KpiCard
          label="Completed Flows"
          value={kpis.completed_flows ?? 0}
          subtext={`${kpis.packets_received ?? 0} packets captured`}
          icon={Activity}
          tone="slate"
          onClick={() => onNavigate('network_monitoring')}
        />
        <KpiCard
          label="Model Forecasts"
          value={kpis.predictions_generated ?? 0}
          subtext={`${kpis.windows_processed ?? 0} 280-D windows evaluated`}
          icon={Cpu}
          tone="blue"
          onClick={() => onNavigate('world_model')}
        />
        <KpiCard
          label="Suspicious Hosts"
          value={(data?.suspicious_hosts || []).length}
          subtext="Tracked across store & audit"
          icon={Server}
          tone="amber"
          onClick={() => onNavigate('host_intelligence')}
        />
      </div>

      {/* Charts Row: Forecast Trajectory + Network Protocol Breakdown + Severity */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-5">
          <CardHeader
            title="Forecast Risk Trajectory"
            subtitle="Observed streaming World Model residual risk (k=1 & peak horizon)"
            icon={Cpu}
            action={
              <Button variant="ghost" size="sm" onClick={() => onNavigate('world_model')}>
                Explore <ArrowRight size={12} />
              </Button>
            }
          />
          <MultiLineChart
            data={trajectory}
            yDomain={[0, 1]}
            series={[
              { key: 'risk_k1', label: 'Horizon k=1', color: '#2563eb' },
              { key: 'risk_peak', label: 'Peak Trajectory', color: '#d97706' },
            ]}
            emptyText="Start a PCAP replay in Traffic Replay Studio to stream real-time World Model risk trajectories."
          />
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader
            title="Observed Network Traffic"
            subtitle="Protocol distribution across completed flows"
            icon={Activity}
            action={
              <Button variant="ghost" size="sm" onClick={() => onNavigate('network_monitoring')}>
                Flows <ArrowRight size={12} />
              </Button>
            }
          />
          <VerticalBarChart
            data={protoBars}
            emptyText="No network flows captured in this backend session yet."
          />
        </Card>

        <Card className="lg:col-span-3">
          <CardHeader
            title="Incident Severity"
            subtitle="Distribution across persisted incidents"
            icon={AlertTriangle}
          />
          <DonutBreakdown segments={sevSegments} />
        </Card>
      </div>

      {/* Middle Row: Suspicious Hosts + Recent Incidents */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        <Card className="xl:col-span-7">
          <CardHeader
            title="Suspicious Hosts & Entities"
            subtitle="Click any host to inspect full behavioral profile and connected peers"
            icon={Server}
            action={
              <Button variant="ghost" size="sm" onClick={() => onNavigate('host_intelligence')}>
                All Hosts <ArrowRight size={12} />
              </Button>
            }
          />
          <DataTable
            columns={hostCols}
            rows={data?.suspicious_hosts || []}
            rowKey={(r) => `${r.source}-${r.ip}`}
            pageSize={6}
            searchable={false}
            onRowClick={(r) => onNavigate('host_intelligence', { hostIp: r.ip })}
            emptyTitle="No suspicious hosts observed"
            emptyDescription="Run correlation analysis or PCAP replay to populate host risk telemetry."
          />
        </Card>

        <Card className="xl:col-span-5">
          <CardHeader
            title="Recent Incidents"
            subtitle="Latest CyberHeal incident dossiers from IncidentApprovalStore"
            icon={ShieldAlert}
            action={
              <Button variant="ghost" size="sm" onClick={() => onNavigate('incident_management')}>
                View Queue <ArrowRight size={12} />
              </Button>
            }
          />
          {(data?.recent_incidents || []).length === 0 ? (
            <EmptyState
              title="No Incidents Recorded"
              description="Triggered predictive or webhook incidents will appear here."
            />
          ) : (
            <div className="divide-y divide-slate-100">
              {(data?.recent_incidents || []).slice(0, 6).map((inc) => (
                <button
                  key={inc.id}
                  type="button"
                  onClick={() => onNavigate('incident_management', { incidentId: inc.id })}
                  className="w-full py-2.5 px-2 -mx-2 rounded-lg hover:bg-slate-50 flex items-center justify-between gap-3 text-left transition-colors"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-blue-700">{inc.id}</span>
                      <SeverityBadge severity={inc.severity} />
                    </div>
                    <div className="text-xs text-slate-800 font-medium truncate mt-0.5">{inc.title}</div>
                    <div className="text-[11px] text-slate-500">
                      Target: <span className="font-mono">{inc.target_ip || 'N/A'}</span> • {formatRelativeTime(inc.updated_at)}
                    </div>
                  </div>
                  <StatusBadge status={inc.status} />
                </button>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Bottom Row: Pending Approvals Overview & System Health Summary */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Card>
          <CardHeader
            title="Pending Human Approvals"
            subtitle="Plans awaiting cryptographic hash authorization (simulation-only)"
            icon={UserCheck}
            action={
              <Button variant="ghost" size="sm" onClick={() => onNavigate('human_approvals')}>
                Open Workspace <ArrowRight size={12} />
              </Button>
            }
          />
          {(data?.pending_approvals || []).length === 0 ? (
            <EmptyState
              icon={UserCheck}
              title="Approval Queue Clear"
              description="No remediation plans currently awaiting human authorization."
            />
          ) : (
            <div className="space-y-2.5">
              {(data?.pending_approvals || []).slice(0, 4).map((app) => (
                <div
                  key={app.id}
                  className="p-3 rounded-lg border border-amber-200 bg-amber-50/40 flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-semibold text-slate-900">{app.id}</span>
                      <StatusBadge status={app.status} />
                    </div>
                    <div className="text-xs text-slate-600 mt-0.5 truncate">
                      Incident <span className="font-mono">{app.incident_id}</span> • Target{' '}
                      <span className="font-mono">{app.target_ip}</span> • Risk{' '}
                      <strong className="tabular-nums">{Number(app.risk_score).toFixed(3)}</strong>
                    </div>
                  </div>
                  <Button size="sm" onClick={() => onNavigate('human_approvals')}>
                    Review
                  </Button>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardHeader
            title="System Health & Checkpoint Status"
            subtitle="Live inference engine, resource telemetry, and checkpoint integrity"
            icon={ShieldCheck}
            action={
              <Button variant="ghost" size="sm" onClick={() => onNavigate('system_health')}>
                Diagnostics <ArrowRight size={12} />
              </Button>
            }
          />
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">World Model Checkpoint</div>
              <div className="font-semibold text-slate-900 mt-1">
                {data?.system_health?.model_info?.model_type || 'StateResidualDynamicsModel'}
              </div>
              <div className="font-mono text-[11px] text-slate-500 mt-0.5 truncate">
                SHA: {data?.system_health?.model_info?.sha256?.slice(0, 16) || 'N/A'}...
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Process Resources</div>
              <div className="font-semibold text-slate-900 mt-1 tabular-nums">
                {data?.system_health?.monitor_health?.memory_rss_mb ?? 0} MB RSS
              </div>
              <div className="text-[11px] text-slate-500 mt-0.5 tabular-nums">
                CPU: {data?.system_health?.monitor_health?.cpu_percent ?? 0}% • Drops:{' '}
                {data?.system_health?.monitor_health?.packet_drops ?? 0}
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Candidate C Status</div>
              <div className="mt-1">
                <StatusBadge status="UNPROMOTED_ISOLATED" />
              </div>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Replay Engine State</div>
              <div className="mt-1">
                <StatusBadge status={data?.monitor_status?.status || 'IDLE'} />
              </div>
            </div>
          </div>
        </Card>
      </div>

      <ShadowOverviewCard onNavigate={onNavigate} refreshSignal={refreshSignal} />
    </div>
  );
}
