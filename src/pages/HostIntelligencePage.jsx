import React, { useCallback, useEffect, useState } from 'react';
import { RefreshCw, Server, ShieldAlert, Network, Activity, Play } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  NoticeBanner,
  SeverityBadge,
  SkeletonTable,
  StatusBadge,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { HorizontalBarList } from '../components/charts/Charts';
import { apiFetch, formatBytes, formatRelativeTime } from '../utils/api';

export default function HostIntelligencePage({ initialHostIp, onNavigate, refreshSignal }) {
  const [data, setData] = useState(null);
  const [selectedIp, setSelectedIp] = useState(initialHostIp || null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [netflowStatus, setNetflowStatus] = useState(null);
  const [selectedSourceId, setSelectedSourceId] = useState('');
  const [netflowResult, setNetflowResult] = useState(null);
  const [netflowBusy, setNetflowBusy] = useState(false);

  const loadHosts = useCallback(async () => {
    try {
      const [res, nfRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/hosts'),
        apiFetch('/api/v1/netflow/status').catch(() => null),
      ]);
      setData(res);
      setNetflowStatus(nfRes);
      if (nfRes?.available_sources?.length > 0) {
        setSelectedSourceId((prev) => prev || nfRes.available_sources[0].id);
      }
      if (initialHostIp) {
        setSelectedIp(initialHostIp);
      } else if (res.hosts?.length > 0) {
        setSelectedIp((prev) => prev || res.hosts[0].ip);
      }
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, [initialHostIp]);

  const runOfflineNetflowAnalysis = async () => {
    const src = (netflowStatus?.available_sources || []).find((s) => s.id === selectedSourceId);
    if (!src) return;
    setNetflowBusy(true);
    try {
      const res = await apiFetch('/api/v1/netflow/analyze', {
        method: 'POST',
        body: JSON.stringify({
          source_path: src.path,
          zip_member: src.zip_member,
          max_rows: 4000,
          correlate_hosts: true,
          route_to_cyberheal: false,
        }),
      });
      setNetflowResult(res);
    } catch (err) {
      setError(err);
    } finally {
      setNetflowBusy(false);
    }
  };

  useEffect(() => {
    loadHosts();
  }, [loadHosts, refreshSignal]);

  useEffect(() => {
    if (initialHostIp) setSelectedIp(initialHostIp);
  }, [initialHostIp]);

  const hosts = data?.hosts || [];
  const host = hosts.find((h) => h.ip === selectedIp) || hosts[0] || null;

  const thresholdBars = host
    ? [
        { label: 'Host Peak Score', value: host.peak_score || 0, color: host.peak_score >= 1.6121 ? '#dc2626' : '#2563eb' },
        { label: 'Calibrated Max (1% FPR)', value: host.calibrated_thresholds?.CTU13_Host_Max_1pct ?? 1.7284, color: '#64748b' },
        { label: 'Calibrated Top-3 Mean (1%)', value: host.calibrated_thresholds?.['CTU-13_Host_Top3_Mean_1pct'] ?? 1.6121, color: '#059669' },
        { label: 'Calibrated Mean (1%)', value: host.calibrated_thresholds?.['CTU-13_Host_Mean_1pct'] ?? 1.4377, color: '#0891b2' },
      ]
    : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Host Intelligence</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Unified endpoint profiles, calibrated threshold comparisons, communication history, connected peers, and incident evidence.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadHosts}>
          <RefreshCw size={13} /> Refresh
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadHosts} />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        {/* Host Selector List */}
        <Card className="lg:col-span-4">
          <CardHeader title={`Observed & Registered Hosts (${hosts.length})`} subtitle="Select a host IP to inspect" icon={Server} />
          {loading && !data ? (
            <SkeletonTable rows={6} />
          ) : (
          <DataTable
            rows={hosts}
            rowKey={(r) => r.ip}
            pageSize={9}
            selectedRowKey={host?.ip}
            onRowClick={(r) => setSelectedIp(r.ip)}
            searchPlaceholder="Search IP or hostname..."
            columns={[
              {
                key: 'ip',
                label: 'IP Address',
                render: (r) => (
                  <div>
                    <div className="font-mono font-semibold text-slate-900">{r.ip}</div>
                    <div className="text-[11px] text-slate-500 truncate">{r.hostname}</div>
                  </div>
                ),
              },
              {
                key: 'criticality',
                label: 'Tier',
                render: (r) => <SeverityBadge severity={r.criticality} />,
              },
              {
                key: 'incidents_count',
                label: 'Inc',
                render: (r) => <span className="tabular-nums font-medium">{r.incidents_count}</span>,
              },
            ]}
          />
          )}
        </Card>

        {/* Detailed Host Profile */}
        <div className="lg:col-span-8 space-y-4">
          {!loading && !host ? (
            <EmptyState
              icon={Server}
              title="No Host Selected"
              description="Select a host from the list to inspect behavioral evidence, thresholds, and communication flows."
            />
          ) : host ? (
            <>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h2 className="text-lg font-mono font-semibold text-slate-900">{host.ip}</h2>
                      <Badge tone="blue">{host.role}</Badge>
                      <SeverityBadge severity={host.criticality} />
                      {host.in_maintenance && <Badge tone="blue">Active Maintenance Window</Badge>}
                      {host.ioc_match && <Badge tone="red">Local IOC Match</Badge>}
                    </div>
                    <p className="text-xs text-slate-500 mt-1">
                      Hostname: <span className="font-mono text-slate-700">{host.hostname}</span> • Allowlisted Ports:{' '}
                      <span className="font-mono">{host.allowlisted_ports?.length ? host.allowlisted_ports.join(', ') : 'None registered'}</span>
                    </p>
                  </div>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => onNavigate('threat_intelligence', { targetIp: host.ip })}
                  >
                    Correlate 6 Signals
                  </Button>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4 text-xs">
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Peak Score</div>
                    <div className="font-semibold text-slate-900 text-base tabular-nums mt-0.5">{host.peak_score.toFixed(4)}</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Related Incidents</div>
                    <div className="font-semibold text-slate-900 text-base tabular-nums mt-0.5">{host.incidents_count}</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Observed Flows</div>
                    <div className="font-semibold text-slate-900 text-base tabular-nums mt-0.5">{host.observed_flows_count}</div>
                  </div>
                  <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                    <div className="text-slate-500">Connected Peers</div>
                    <div className="font-semibold text-slate-900 text-base tabular-nums mt-0.5">{host.connected_hosts?.length ?? 0}</div>
                  </div>
                </div>
              </Card>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card>
                  <CardHeader title="Threshold Comparison" subtitle="Host peak score vs Val {4,13} calibrated thresholds" icon={Activity} />
                  <HorizontalBarList items={thresholdBars} />
                </Card>

                <Card>
                  <CardHeader title="Connected Hosts & IOC Context" subtitle="Observed flow peers and ThreatIntelStore evidence" icon={Network} />
                  {host.ioc_match && (
                    <div className="mb-3 p-2.5 rounded-lg bg-red-50 border border-red-200 text-xs text-red-900">
                      <strong>IOC Match ({host.ioc_match.source}):</strong> {host.ioc_match.description}
                    </div>
                  )}
                  {host.connected_hosts?.length > 0 ? (
                    <div className="flex flex-wrap gap-1.5">
                      {host.connected_hosts.map((peer) => (
                        <button
                          key={peer}
                          type="button"
                          onClick={() => setSelectedIp(peer)}
                          className="px-2.5 py-1 rounded-md border border-slate-200 bg-slate-50 hover:bg-blue-50 hover:border-blue-300 font-mono text-xs text-slate-800"
                        >
                          {peer}
                        </button>
                      ))}
                    </div>
                  ) : (
                    <EmptyState
                      title="No Live Communication Peers"
                      description="Run Traffic Replay Studio to map packet-level peers for this host."
                    />
                  )}
                </Card>
              </div>

              {/* Behavioural Evidence & Phase 3.4.2 Audit Cards */}
              {host.audit_cards?.length > 0 && (
                <Card>
                  <CardHeader title="Behavioural & Model Attribution Evidence (Phase 3.4.2)" subtitle="Corrected incident cards distinguishing MODEL_ATTRIBUTION vs FEATURE_DEVIATION" />
                  <div className="space-y-3">
                    {host.audit_cards.map((card) => (
                      <div key={card.incident_id} className="p-3 rounded-lg border border-slate-200 bg-slate-50 text-xs space-y-2">
                        <div className="flex items-center justify-between flex-wrap gap-2">
                          <span className="font-mono font-semibold text-blue-700">{card.incident_id}</span>
                          <span className="text-slate-500">
                            Window: <span className="font-mono">{card.window_start_time}</span> • Score{' '}
                            <strong>{Number(card.calibrated_tail_score).toFixed(4)}</strong>
                          </span>
                        </div>
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                          {(card.top_quantitative_evidence || []).slice(0, 4).map((ev, i) => (
                            <div key={i} className="p-2 rounded bg-white border border-slate-200">
                              <div className="flex items-center justify-between">
                                <span className="font-mono font-medium text-slate-800">{ev.feature_name}</span>
                                <Badge tone={ev.evidence_category === 'MODEL_ATTRIBUTION' ? 'blue' : 'amber'}>
                                  {ev.evidence_category || 'EVIDENCE'}
                                </Badge>
                              </div>
                              <div className="text-[11px] text-slate-500 mt-1">
                                Obs: {Number(ev.observed_value).toFixed(3)} • {Number(ev.deviation_in_mads).toFixed(1)}x MAD • {ev.contribution_direction}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              {/* Related Incidents & Flows */}
              <Card>
                <CardHeader title="Related Incidents & Communication History" icon={ShieldAlert} />
                {host.incidents?.length > 0 ? (
                  <div className="space-y-2 mb-4">
                    {host.incidents.map((inc) => (
                      <button
                        key={inc.id}
                        type="button"
                        onClick={() => onNavigate('incident_management', { incidentId: inc.id })}
                        className="w-full p-2.5 rounded-lg border border-slate-200 hover:border-blue-300 flex items-center justify-between text-xs text-left"
                      >
                        <div>
                          <span className="font-mono font-semibold text-blue-700 mr-2">{inc.id}</span>
                          <span className="font-medium text-slate-800">{inc.title}</span>
                          <span className="text-slate-400 ml-2">{formatRelativeTime(inc.updated_at)}</span>
                        </div>
                        <StatusBadge status={inc.status} />
                      </button>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500 mb-3">No incidents directly linked to {host.ip}.</p>
                )}

                {host.recent_flows?.length > 0 && (
                  <DataTable
                    searchable={false}
                    pageSize={5}
                    rows={host.recent_flows}
                    rowKey={(r, i) => r.flow_id || i}
                    columns={[
                      { key: 'src_ip', label: 'Source', render: (r) => <span className="font-mono">{r.src_ip}:{r.src_port}</span> },
                      { key: 'dst_ip', label: 'Destination', render: (r) => <span className="font-mono">{r.dst_ip}:{r.dst_port}</span> },
                      { key: 'protocol_name', label: 'Proto', render: (r) => <Badge tone="blue">{r.protocol_name}</Badge> },
                      { key: 'byte_count', label: 'Bytes', render: (r) => <span className="tabular-nums">{formatBytes(r.byte_count)}</span> },
                    ]}
                  />
                )}
              </Card>
            </>
          ) : null}
        </div>
      </div>

      {/* Offline Native Argus NetFlow (14-D -> 31-D Surrogate) Host Analysis */}
      <Card>
        <CardHeader
          title="Offline Native Argus NetFlow Host Surrogate (14-D -> 31-D)"
          subtitle="Authorized offline .binetflow / CSV ingestion cleanly isolated from the 280-D CIC-IDS2017 World Model"
          icon={Network}
        />
        <div className="space-y-3 text-xs">
          <NoticeBanner tone="amber" icon={ShieldAlert} title="Schema Separation Boundary (280-D Incompatible)">
            {netflowStatus?.compatibility_note ||
              'Native 14-D Argus NetFlow flows route strictly through the 31-D NetFlowSurrogate + HostAggregator pipeline; never fed into 280-D World Model.'}
          </NoticeBanner>
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={selectedSourceId}
              onChange={(e) => setSelectedSourceId(e.target.value)}
              aria-label="Select offline NetFlow source"
              className="flex-1 min-w-[260px] px-2.5 py-1.5 rounded-lg border border-slate-200 bg-white font-mono text-xs"
            >
              {(netflowStatus?.available_sources || []).length === 0 ? (
                <option value="">No offline .binetflow sources indexed</option>
              ) : (
                netflowStatus.available_sources.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.source_type})
                  </option>
                ))
              )}
            </select>
            <Button
              size="sm"
              variant="primary"
              disabled={!selectedSourceId || netflowBusy}
              onClick={runOfflineNetflowAnalysis}
            >
              <Play size={13} /> {netflowBusy ? 'Analyzing NetFlow...' : 'Run Offline NetFlow Analysis'}
            </Button>
          </div>
          {netflowResult && (
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center gap-2">
                <StatusBadge status={netflowResult.status} />
                <Badge tone="blue">Model: {netflowResult.model_used}</Badge>
                <Badge tone="neutral">Hosts Evaluated: {netflowResult.hosts_evaluated}</Badge>
                <Badge tone="amber">Flagged Hosts: {netflowResult.hosts_flagged}</Badge>
                <Badge tone="neutral">280-D Compatible: {String(netflowResult.schema_compatibility?.world_model_280d_compatible)}</Badge>
              </div>
              <DataTable
                rows={netflowResult.host_findings || []}
                rowKey={(r) => r.host_ip}
                pageSize={5}
                columns={[
                  { key: 'host_ip', label: 'Src Host IP', render: (r) => <span className="font-mono font-semibold">{r.host_ip}</span> },
                  { key: 'flow_count', label: 'Flows', render: (r) => <span className="tabular-nums">{r.flow_count}</span> },
                  { key: 'mean_topk_score', label: 'Top-K Score', render: (r) => <span className="tabular-nums font-semibold">{r.mean_topk_score}</span> },
                  { key: 'unique_dst_ips', label: 'Fanout Dst', render: (r) => <span className="tabular-nums">{r.unique_dst_ips}</span> },
                  { key: 'flagged', label: 'Flagged', render: (r) => (r.flagged ? <Badge tone="red">FLAGGED</Badge> : <Badge tone="neutral">NORMAL</Badge>) },
                  { key: 'threat_assessment_category', label: 'Correlation', render: (r) => <span>{r.threat_assessment_category || 'N/A'}</span> },
                ]}
              />
            </div>
          )}
        </div>
      </Card>
    </div>
  );
}
