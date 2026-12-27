import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { Activity, AlertTriangle, CheckCircle2, Download, Eye, Lock, Pause, Play, PlayCircle, Power, RefreshCw, ShieldAlert, Square, Wifi } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  Drawer,
  EmptyState,
  ErrorBanner,
  KpiCard,
  NoticeBanner,
  StatusBadge,
} from '../components/ui/Primitives';
import DataTable from '../components/ui/DataTable';
import { MultiLineChart, VerticalBarChart } from '../components/charts/Charts';
import { API_BASE, apiFetch, exportDataToJson, exportRowsToCsv, formatBytes, formatTimestamp } from '../utils/api';
import { useSettings } from '../context/SettingsContext';

export default function NetworkMonitoringPage({ onNavigate, refreshSignal }) {
  const { settings } = useSettings();
  const [data, setData] = useState(null);
  const [liveInfo, setLiveInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [actionMsg, setActionMsg] = useState(null);
  const [busy, setBusy] = useState(false);
  const [protoFilter, setProtoFilter] = useState('ALL');
  const [selectedFlow, setSelectedFlow] = useState(null);

  // Authorized capture form state
  const [selectedIface, setSelectedIface] = useState('');
  const [authScope, setAuthScope] = useState('LOCAL_HOST_PASSIVE');
  const [durationSec, setDurationSec] = useState(300);
  const [ownerOk, setOwnerOk] = useState(false);
  const [passiveOk, setPassiveOk] = useState(false);
  const [metaOk, setMetaOk] = useState(false);
  const [allowLiveShadow, setAllowLiveShadow] = useState(false);

  const loadTraffic = useCallback(async () => {
    try {
      const [res, liveRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/traffic?limit=300'),
        apiFetch('/api/v1/monitor/live/status').catch(() => null),
      ]);
      setData(res);
      if (liveRes) {
        setLiveInfo(liveRes);
        const ifaces = liveRes?.readiness?.interfaces || [];
        if (ifaces.length > 0) {
          const pref = ifaces.find((i) => i.eligible_for_passive_capture && !i.is_loopback) || ifaces[0];
          if (pref) setSelectedIface((prev) => prev || pref.name);
        }
      }
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTraffic();
    if (!settings.autoRefreshSeconds) return;
    const id = setInterval(loadTraffic, settings.autoRefreshSeconds * 1000);
    return () => clearInterval(id);
  }, [loadTraffic, settings.autoRefreshSeconds, refreshSignal]);

  const flows = useMemo(() => {
    const all = data?.flows || [];
    if (protoFilter === 'ALL') return all;
    return all.filter((f) => String(f.protocol_name || '').toUpperCase() === protoFilter);
  }, [data, protoFilter]);

  const stats = data?.flow_stats || {};
  const protoDist = data?.protocol_distribution || {};
  const readiness = liveInfo?.readiness || {};
  const authState = liveInfo?.authorization || {};
  const monStatus = liveInfo?.monitor_status || data?.monitor_status || {};
  const monHealth = liveInfo?.monitor_health || {};
  const shadowStatus = liveInfo?.shadow_status || {};
  const latestShadow = liveInfo?.latest_live_shadow || null;
  const interfacesList = readiness?.interfaces || [];
  const currentState = monStatus?.status || 'IDLE';
  const adapterStats = monStatus?.adapter_stats || {};
  const isRunning = currentState === 'RUNNING';
  const isPaused = currentState === 'PAUSED';

  const handleAuthorizeLive = async () => {
    setBusy(true);
    setError(null);
    setActionMsg(null);
    try {
      const res = await apiFetch('/api/v1/monitor/live/authorize', {
        method: 'POST',
        body: JSON.stringify({
          interface: selectedIface,
          authorized_scope: authScope,
          owner_confirmed: ownerOk,
          passive_only_confirmed: passiveOk,
          metadata_only_confirmed: metaOk,
          max_duration_seconds: Number(durationSec),
          live_shadow_allowed: allowLiveShadow,
        }),
      });
      setActionMsg(`Authorization grant ${res.grant?.grant_id} issued for '${selectedIface}' (${durationSec}s passive-only).`);
      await loadTraffic();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const handleLiveControl = async (action) => {
    setBusy(true);
    setError(null);
    setActionMsg(null);
    try {
      let res;
      if (action === 'start') {
        res = await apiFetch('/api/v1/monitor/start', {
          method: 'POST',
          body: JSON.stringify({ mode: 'LIVE_INTERFACE', interface: selectedIface, bpf_filter: 'ip or ip6' }),
        });
      } else if (action === 'revoke') {
        res = await apiFetch('/api/v1/monitor/live/revoke', { method: 'POST', body: JSON.stringify({ reason: 'Operator UI revoke' }) });
      } else if (action === 'shadow_emergency') {
        res = await apiFetch('/api/v1/shadow/emergency-shutdown', { method: 'POST', body: JSON.stringify({ reason: 'Network Monitoring emergency shadow stop' }) });
      } else {
        res = await apiFetch(`/api/v1/monitor/${action}`, { method: 'POST' });
      }
      setActionMsg(`Operation '${action}' completed (${res?.status || 'OK'}).`);
      await loadTraffic();
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const downloadLiveStats = async (fmtType) => {
    try {
      const tok = window.sessionStorage.getItem('trinetra_operator_token') || '';
      const res = await fetch(`${API_BASE}/api/v1/monitor/live/export?fmt=${fmtType}&limit=300`, {
        headers: tok ? { 'X-TRINETRA-Token': tok } : {},
      });
      if (res.status === 401) {
        window.dispatchEvent(new CustomEvent('trinetra:auth-required', { detail: { path: '/api/v1/monitor/live/export', status: 401 } }));
        throw new Error('Operator token required (HTTP 401)');
      }
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const txt = await res.text();
      const blob = new Blob([txt], { type: fmtType === 'csv' ? 'text/csv' : 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `trinetra_live_session.${fmtType === 'csv' ? 'csv' : 'json'}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err);
    }
  };
  const protoBars = [
    { label: 'TCP', value: protoDist.TCP || 0, color: '#2563eb' },
    { label: 'UDP', value: protoDist.UDP || 0, color: '#0891b2' },
    { label: 'ICMP', value: protoDist.ICMP || 0, color: '#6366f1' },
    { label: 'OTHER', value: protoDist.OTHER || 0, color: '#64748b' },
  ];

  const volumeData = (data?.volume_series || []).map((v) => ({
    label: `#${v.idx}`,
    bytes: v.bytes,
    packets: v.packets,
  }));

  const columns = [
    {
      key: 'flow_id',
      label: 'Flow 5-Tuple / ID',
      render: (r) => <span className="font-mono text-[11px] text-slate-800">{r.flow_id}</span>,
    },
    {
      key: 'src_ip',
      label: 'Source',
      render: (r) => (
        <span className="font-mono">
          {r.src_ip}:{r.src_port}
        </span>
      ),
    },
    {
      key: 'dst_ip',
      label: 'Destination',
      render: (r) => (
        <span className="font-mono">
          {r.dst_ip}:{r.dst_port}
        </span>
      ),
    },
    {
      key: 'protocol_name',
      label: 'Protocol',
      render: (r) => <Badge tone="blue">{r.protocol_name}</Badge>,
    },
    {
      key: 'packet_count',
      label: 'Packets',
      render: (r) => <span className="tabular-nums">{r.packet_count}</span>,
    },
    {
      key: 'byte_count',
      label: 'Bytes',
      render: (r) => <span className="tabular-nums">{formatBytes(r.byte_count)}</span>,
    },
    {
      key: 'duration_s',
      label: 'Duration',
      render: (r) => <span className="tabular-nums">{Number(r.duration_s || 0).toFixed(3)}s</span>,
    },
    {
      key: 'inspect',
      label: '',
      sortable: false,
      render: (r) => (
        <Button variant="ghost" size="sm" onClick={() => setSelectedFlow(r)}>
          <Eye size={13} /> Inspect
        </Button>
      ),
    },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Network Monitoring</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Real-time bidirectional flow aggregation, protocol breakdown, and packet rate telemetry.
          </p>
        </div>
        <div className="flex items-center gap-2 flex-wrap">
          <StatusBadge status={currentState} />
          <Badge tone={readiness?.live_capture_ready ? 'emerald' : 'amber'}>
            {readiness?.readiness_status || 'CHECKING_READINESS'}
          </Badge>
          <Button variant="secondary" size="sm" onClick={loadTraffic}>
            <RefreshCw size={13} /> Refresh
          </Button>
          <Button variant="secondary" size="sm" onClick={() => downloadLiveStats('csv')}>
            <Download size={13} /> Export Stats CSV
          </Button>
          <Button variant="secondary" size="sm" onClick={() => downloadLiveStats('json')}>
            <Download size={13} /> Export Stats JSON
          </Button>
          <Button variant="danger" size="sm" disabled={busy} onClick={() => handleLiveControl('shadow_emergency')}>
            <Lock size={13} /> Emergency Shadow Stop
          </Button>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadTraffic} />
      {actionMsg && (
        <NoticeBanner tone="emerald" icon={CheckCircle2} title="Monitoring Control Update">
          {actionMsg}
        </NoticeBanner>
      )}

      {readiness && !readiness.live_capture_ready && (
        <NoticeBanner tone="amber" icon={AlertTriangle} title={`Windows / OS Live Capture Readiness: ${readiness.readiness_status}`}>
          {(readiness.blockers || []).join(' ')} Passive capture stays disabled cleanly; deterministic PCAP replay remains fully operational in Traffic Replay Studio.
        </NoticeBanner>
      )}

      {/* Windows Readiness, Authorized Scope & Lifecycle Console */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-7">
          <CardHeader
            title="Authorized Passive Capture Scope & Controls"
            subtitle="Explicit owner, passive-only, and metadata-only consent required before LIVE_INTERFACE activation (SAFE_MODE=True)"
            icon={Wifi}
            action={<Badge tone={authState?.authorized ? 'emerald' : 'neutral'}>{authState?.authorized ? `AUTHORIZED (${authState?.grant?.remaining_seconds}s)` : 'UNAUTHORISED / DEFAULT OFF'}</Badge>}
          />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs mb-3">
            <div>
              <label className="block font-medium text-slate-700 mb-1">Network Interface</label>
              <select
                value={selectedIface}
                onChange={(e) => setSelectedIface(e.target.value)}
                aria-label="Select network interface"
                className="w-full px-2.5 py-2 rounded-lg border border-slate-200 bg-white text-slate-800"
              >
                {interfacesList.length === 0 ? <option value="">No adapters discovered</option> : interfacesList.map((ifa) => (
                  <option key={ifa.name} value={ifa.name}>
                    {ifa.name} [{ifa.status}] {ifa.ip ? `(${ifa.ip})` : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Authorized Scope</label>
              <select
                value={authScope}
                onChange={(e) => setAuthScope(e.target.value)}
                className="w-full px-2.5 py-2 rounded-lg border border-slate-200 bg-white text-slate-800"
              >
                <option value="LOCAL_HOST_PASSIVE">LOCAL_HOST_PASSIVE (User Host)</option>
                <option value="AUTHORIZED_LAB_SEGMENT">AUTHORIZED_LAB_SEGMENT</option>
                <option value="ISOLATED_LOOPBACK_TEST">ISOLATED_LOOPBACK_TEST</option>
              </select>
            </div>
            <div>
              <label className="block font-medium text-slate-700 mb-1">Max Duration (sec)</label>
              <input
                type="number"
                min={10}
                max={1800}
                value={durationSec}
                onChange={(e) => setDurationSec(e.target.value)}
                className="w-full px-2.5 py-2 rounded-lg border border-slate-200 text-slate-800 tabular-nums"
              />
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px] text-slate-700 mb-3 p-2.5 rounded-lg bg-slate-50 border border-slate-200">
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={ownerOk} onChange={(e) => setOwnerOk(e.target.checked)} />
              <span>User-owned / explicitly authorized network</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={passiveOk} onChange={(e) => setPassiveOk(e.target.checked)} />
              <span>Passive observation only (no scans or attacks)</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={metaOk} onChange={(e) => setMetaOk(e.target.checked)} />
              <span>Metadata only (zero payloads, passwords, tokens)</span>
            </label>
            <label className="inline-flex items-center gap-2 cursor-pointer">
              <input type="checkbox" checked={allowLiveShadow} onChange={(e) => setAllowLiveShadow(e.target.checked)} />
              <span>Allow isolated live_280d shadow observer</span>
            </label>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button variant="secondary" size="sm" disabled={busy || !selectedIface} onClick={handleAuthorizeLive}>
              <CheckCircle2 size={13} /> Authorize Scope
            </Button>
            <Button variant="primary" size="sm" disabled={busy || isRunning || isPaused || !selectedIface} onClick={() => handleLiveControl('start')}>
              <Play size={13} /> Start Monitoring
            </Button>
            <Button variant="secondary" size="sm" disabled={busy || !isRunning} onClick={() => handleLiveControl('pause')}>
              <Pause size={13} /> Pause
            </Button>
            <Button variant="success" size="sm" disabled={busy || !isPaused} onClick={() => handleLiveControl('resume')}>
              <Play size={13} /> Resume
            </Button>
            <Button variant="danger" size="sm" disabled={busy || (!isRunning && !isPaused)} onClick={() => handleLiveControl('stop')}>
              <Square size={13} /> Stop
            </Button>
            <Button variant="ghost" size="sm" disabled={busy || !authState?.authorized} onClick={() => handleLiveControl('revoke')}>
              <Power size={13} /> Revoke Auth
            </Button>
          </div>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader
            title="Live Pipeline & Shadow Telemetry"
            subtitle="Measured adapter throughput, latency, resource headroom & live_280d inference"
            icon={ShieldAlert}
          />
          <div className="grid grid-cols-2 gap-2.5 text-xs">
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Rate & Throughput</div>
              <div className="font-semibold text-slate-900 mt-0.5 tabular-nums">{adapterStats.packet_rate_pps ?? 0} pps</div>
              <div className="text-[11px] text-slate-500">{formatBytes(monStatus.bytes_observed ?? adapterStats.bytes_captured ?? 0)} total</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Flow Processing Latency</div>
              <div className="font-semibold text-blue-700 mt-0.5 font-mono tabular-nums">
                {monStatus.flow_latency_p50_ms ?? 'N/A'} / {monStatus.flow_latency_p95_ms ?? 'N/A'} ms
              </div>
              <div className="text-[11px] text-slate-500">Queue: {monHealth.packet_queue_usage_pct ?? 0}%</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Resources (RAM / CPU)</div>
              <div className="font-semibold text-slate-900 mt-0.5 tabular-nums">
                {monHealth.ram_available_gb ?? readiness?.runtime_resources?.free_ram_gb ?? 'N/A'} GB free
              </div>
              <div className="text-[11px] text-slate-500">RSS: {monHealth.memory_rss_mb ?? 0} MB • CPU: {monHealth.cpu_percent ?? 0}%</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Shadow Queue & Coverage</div>
              <div className="font-semibold text-slate-900 mt-0.5 tabular-nums">
                Q: {shadowStatus.queue_size ?? 0}/{shadowStatus.max_queue_size ?? 64} ({shadowStatus.queue_utilization_pct ?? 0}%) • {shadowStatus.coverage_pct ?? 100}%
              </div>
              <div className="text-[11px] text-slate-500 truncate">
                Done: {shadowStatus.completed_predictions ?? 0} • Shed: {shadowStatus.dropped_queue_full ?? 0} • OOD: {shadowStatus.ood_count ?? 0}
              </div>
            </div>
          </div>
          <div className="mt-2.5 text-[11px] text-slate-500 flex flex-wrap gap-3">
            <span>Out: <strong>{monStatus?.direction_counts?.LOCAL_OUTBOUND ?? 0}</strong></span>
            <span>In: <strong>{monStatus?.direction_counts?.LOCAL_INBOUND ?? 0}</strong></span>
            <span>Internal: <strong>{monStatus?.direction_counts?.LOCAL_INTERNAL ?? 0}</strong></span>
            <span>Npcap: <strong>{readiness?.npcap?.wpcap_dll_present ? 'Installed' : 'Not Installed'}</strong></span>
            <span>IPv4/v6: <strong>{readiness?.ipv4_supported ? 'Yes' : 'No'}/{readiness?.ipv6_supported ? 'Yes' : 'No'}</strong></span>
          </div>
        </Card>
      </div>

      {/* Counters */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Active Flows" value={stats.active_flows ?? 0} subtext="Open in aggregator table" icon={Activity} tone="blue" />
        <KpiCard label="Completed Flows" value={stats.total_flows_completed ?? 0} subtext="78-D features extracted" icon={Activity} tone="emerald" />
        <KpiCard label="Packets Processed" value={stats.total_packets_processed ?? 0} subtext={`Drops: ${data?.monitor_status?.packet_drops ?? 0}`} icon={Activity} tone="slate" />
        <KpiCard label="Idle / Forced Evictions" value={(stats.evictions_idle ?? 0) + (stats.evictions_forced ?? 0)} subtext={`Timeout ${stats.idle_timeout_s ?? 30}s`} icon={Activity} tone="amber" />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-7">
          <CardHeader title="Flow Traffic Volume" subtitle="Bytes observed across recent finalized flows" icon={Activity} />
          <MultiLineChart
            data={volumeData}
            series={[{ key: 'bytes', label: 'Flow Bytes', color: '#2563eb' }]}
            emptyText="No finalized flows available yet. Run PCAP replay in Traffic Replay Studio to populate real flow volumes."
          />
        </Card>
        <Card className="lg:col-span-5">
          <CardHeader title="Protocol Analysis" subtitle="TCP / UDP / ICMP distribution from RealtimeFlowAggregator" icon={Activity} />
          <VerticalBarChart data={protoBars} emptyText="No protocol counts recorded yet." />
        </Card>
      </div>

      {/* Flows Table */}
      <Card>
        <CardHeader
          title={`Captured Network Flows (${flows.length})`}
          subtitle="Searchable and sortable bidirectional flow table. Click a row to inspect detailed metrics."
          icon={Activity}
          action={
            <div className="flex items-center gap-1">
              {['ALL', 'TCP', 'UDP', 'ICMP'].map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setProtoFilter(p)}
                  className={`px-2.5 py-1 rounded-md text-xs font-medium border transition-colors ${
                    protoFilter === p
                      ? 'bg-blue-600 text-white border-blue-600'
                      : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                  }`}
                >
                  {p}
                </button>
              ))}
            </div>
          }
        />

        {!loading && flows.length === 0 ? (
          <EmptyState
            icon={PlayCircle}
            title="No Live or Replayed Flows Captured Yet"
            description="TRINETRA never displays fabricated flow rows. Start a deterministic PCAP replay (e.g., synthetic_trace.pcap) or live capture session to inspect genuine flow telemetry."
            action={
              <Button onClick={() => onNavigate('traffic_replay')}>
                <PlayCircle size={14} /> Open Traffic Replay Studio
              </Button>
            }
          />
        ) : (
          <DataTable
            columns={columns}
            rows={flows}
            rowKey={(r, i) => r.flow_id || i}
            searchPlaceholder="Filter by IP, port, protocol, flow ID..."
            onRowClick={(r) => setSelectedFlow(r)}
            selectedRowKey={selectedFlow?.flow_id}
          />
        )}
      </Card>

      {/* Flow Inspection Drawer */}
      <Drawer
        open={Boolean(selectedFlow)}
        onClose={() => setSelectedFlow(null)}
        title="Flow Inspection"
        subtitle={selectedFlow?.flow_id}
      >
        {selectedFlow && (
          <div className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3">
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <div className="text-slate-500">Source Endpoint</div>
                <div className="font-mono font-semibold text-slate-900 mt-1">
                  {selectedFlow.src_ip}:{selectedFlow.src_port}
                </div>
              </div>
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200">
                <div className="text-slate-500">Destination Endpoint</div>
                <div className="font-mono font-semibold text-slate-900 mt-1">
                  {selectedFlow.dst_ip}:{selectedFlow.dst_port}
                </div>
              </div>
            </div>

            <div className="border border-slate-200 rounded-xl divide-y divide-slate-100">
              {[
                ['Protocol', `${selectedFlow.protocol_name} (IP Proto ${selectedFlow.protocol})`],
                ['Start Time', formatTimestamp(selectedFlow.flow_start_time)],
                ['End Time', formatTimestamp(selectedFlow.flow_end_time)],
                ['Duration', `${Number(selectedFlow.duration_s || 0).toFixed(4)} seconds`],
                ['Total Packets / Bytes', `${selectedFlow.packet_count} packets / ${formatBytes(selectedFlow.byte_count)}`],
                ['Direction & Termination', `${selectedFlow.flow_direction || 'OBSERVED_BIDIR'} • ${selectedFlow.termination_status || 'IDLE_TIMEOUT'}`],
                ['Privacy Mode', `Metadata Only (Payload Stripped: ${String(selectedFlow.payload_stripped ?? true)})`],
                ['Flow Byte Rate', `${selectedFlow.flow_bytes_per_s ?? 0} B/s`],
                ['Flow Packet Rate', `${selectedFlow.flow_packets_per_s ?? 0} pkt/s`],
                ['TCP Flags (SYN / ACK / RST)', `${selectedFlow.syn_flag_cnt ?? 0} / ${selectedFlow.ack_flag_cnt ?? 0} / ${selectedFlow.rst_flag_cnt ?? 0}`],
              ].map(([k, v]) => (
                <div key={k} className="px-3.5 py-2.5 flex items-center justify-between gap-4">
                  <span className="text-slate-500">{k}</span>
                  <span className="font-mono text-slate-900 font-medium">{v}</span>
                </div>
              ))}
            </div>

            <div className="flex items-center gap-2 pt-2">
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  onNavigate('host_intelligence', { hostIp: selectedFlow.src_ip });
                  setSelectedFlow(null);
                }}
              >
                Inspect Source Host ({selectedFlow.src_ip})
              </Button>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  onNavigate('threat_intelligence', { targetIp: selectedFlow.dst_ip });
                  setSelectedFlow(null);
                }}
              >
                Correlate Destination
              </Button>
            </div>
          </div>
        )}
      </Drawer>
    </div>
  );
}
