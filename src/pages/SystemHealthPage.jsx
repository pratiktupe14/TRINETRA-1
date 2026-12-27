import React, { useCallback, useEffect, useState } from 'react';
import { Cpu, Database, HeartPulse, Lock, Radio, RefreshCw, ShieldCheck } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  KpiCard,
  SkeletonCard,
  SkeletonTable,
  StatusBadge,
} from '../components/ui/Primitives';
import { apiFetch, formatBytes, formatTimestamp } from '../utils/api';
import { ShadowWorkerHealthCard } from '../components/ShadowIntelligencePanels';

export default function SystemHealthPage({ backendOnline, wsConnected, refreshSignal }) {
  const [health, setHealth] = useState(null);
  const [netflowStatus, setNetflowStatus] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadHealth = useCallback(async () => {
    try {
      const [res, nfRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/system-health'),
        apiFetch('/api/v1/netflow/status').catch(() => null),
      ]);
      setHealth(res);
      setNetflowStatus(nfRes);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadHealth();
  }, [loadHealth, refreshSignal]);

  const ckpt = health?.active_checkpoint || {};
  const candC = health?.candidate_c || {};
  const res = health?.resources || {};
  const replay = health?.replay_engine || {};
  const guard = health?.guardian || {};
  const infPerf = health?.inference_performance || {};
  const shadowHealth = health?.shadow_queue_health || {};
  const shadowStats = shadowHealth?.stats || {};
  const sqliteDb = health?.sqlite_database || {};
  const auditInt = health?.audit_integrity || {};
  const optMap = Object.fromEntries((infPerf.optimization_metrics || []).map((m) => [m.metric, m]));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">System Health</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            FastAPI diagnostics, WebSocket feed, SQLite WAL persistence, SHA-256 hash-linked audit verification, frozen checkpoints, and Native NetFlow boundary health.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadHealth}>
          <RefreshCw size={13} /> Refresh Diagnostics
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadHealth} />

      {loading && !health ? (
        <div className="space-y-4">
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
            <SkeletonCard />
          </div>
          <SkeletonTable rows={6} />
        </div>
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <KpiCard
              label="API Connectivity"
              value={backendOnline ? 'ONLINE' : 'OFFLINE'}
              subtext={health?.offline_operations ? '100% Offline-Capable' : 'FastAPI :8000'}
              icon={HeartPulse}
              tone={backendOnline ? 'emerald' : 'red'}
            />
            <KpiCard
              label="WebSocket Feed"
              value={wsConnected ? 'STREAMING' : 'DISCONNECTED'}
              subtext={`Active WS Clients: ${health?.websocket?.active_clients ?? 0}`}
              icon={Radio}
              tone={wsConnected ? 'blue' : 'amber'}
            />
            <KpiCard
              label="SQLite Database"
              value={`v${sqliteDb.current_version ?? 2} WAL`}
              subtext={`${formatBytes(sqliteDb.db_size_bytes || 0)} • ${Object.keys(sqliteDb.table_counts || {}).length} entity tables (12 total)`}
              icon={Database}
              tone={sqliteDb.db_exists ? 'emerald' : 'red'}
            />
            <KpiCard
              label="Hash-Chain Audit"
              value={auditInt.overall_valid ? 'VERIFIED' : 'CHECK_REQUIRED'}
              subtext={`${auditInt.sqlite_audit_chain?.total_events ?? 0} SQLite + ${auditInt.local_hash_ledger?.blocks ?? 0} blocks`}
              icon={Lock}
              tone={auditInt.overall_valid ? 'emerald' : 'red'}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader title="Model Checkpoints & Immutable Hash Governance" icon={Cpu} />
              <div className="space-y-3 text-xs">
                <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">Production World Model</span>
                    <StatusBadge status={ckpt.status || 'UNKNOWN'} />
                  </div>
                  <div className="mt-1 text-slate-600">
                    Architecture: <strong>{ckpt.model_type || 'StateResidualDynamicsModel'}</strong> ({ckpt.state_feature_dim || 280}-D)
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-slate-500 break-all">
                    Path: {ckpt.weights_file || 'artifacts/world_model/best_model.pt'}
                  </div>
                  <div className="mt-0.5 font-mono text-[11px] text-slate-500 break-all">
                    SHA-256: {ckpt.sha256 || 'N/A'}
                  </div>
                </div>

                <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">Candidate C (Shadow Model)</span>
                    <StatusBadge status={candC.status || 'UNPROMOTED'} />
                  </div>
                  <div className="mt-1 text-slate-600">
                    Promotion Status: <strong>DO NOT PROMOTE (Frozen / Shadow Evaluation Only)</strong>
                  </div>
                  <div className="mt-1 font-mono text-[11px] text-slate-500 break-all">
                    SHA-256: {candC.sha256 || 'Not present'}
                  </div>
                </div>
              </div>
            </Card>

            <Card>
              <CardHeader title="SQLite WAL Storage, Native NetFlow & Subsystems" icon={Database} />
              <div className="border border-slate-200 rounded-xl divide-y divide-slate-100 text-xs">
                <div className="px-3.5 py-2.5 flex items-center justify-between">
                  <span className="text-slate-500">SQLite DB Path</span>
                  <span className="font-mono text-[11px] text-slate-800">{sqliteDb.db_path || 'artifacts/incidents/cyberheal.db'}</span>
                </div>
                <div className="px-3.5 py-2.5 flex items-center justify-between">
                  <span className="text-slate-500">SAFE_MODE & Guardian</span>
                  <Badge tone="emerald">SAFE_MODE={String(guard.safe_mode)} • {guard.protected_assets_count ?? 0} assets</Badge>
                </div>
                <div className="px-3.5 py-2.5 flex items-center justify-between">
                  <span className="text-slate-500">Replay Engine State</span>
                  <StatusBadge status={replay.status || 'IDLE'} />
                </div>
                <div className="px-3.5 py-2.5 flex items-center justify-between">
                  <span className="text-slate-500">Offline NetFlow Surrogate (31-D)</span>
                  <Badge tone="blue">{netflowStatus?.available_sources?.length ?? 0} authorized sources (280-D isolated)</Badge>
                </div>
                <div className="px-3.5 py-2.5 flex items-center justify-between">
                  <span className="text-slate-500">Npcap Capture Readiness</span>
                  <Badge tone={health?.npcap_capture_readiness?.scapy_available ? 'emerald' : 'amber'}>
                    {health?.npcap_capture_readiness?.npcap_installed ? 'Npcap Ready' : 'Not Installed'} • {health?.npcap_capture_readiness?.selected_interface || 'Offline'}
                  </Badge>
                </div>
                <div className="px-3.5 py-2.5 flex items-center justify-between">
                  <span className="text-slate-500">Process Resources, GPU & Disk</span>
                  <span className="font-mono tabular-nums">
                    {res.memory_rss_mb ?? 0} MB • {res.gpu?.available ? `${res.gpu.name} (${res.gpu.vram_used_mb}/${res.gpu.vram_total_mb} MB)` : 'GPU N/A'} • {res.disk ? `${res.disk.used_gb}/${res.disk.total_gb} GB` : 'N/A'}
                  </span>
                </div>
              </div>
            </Card>
          </div>

          {/* SQLite Table Row Counts */}
          {sqliteDb.table_counts && (
            <Card>
              <CardHeader
                title="Persisted SQLite Schema v2 Table Counts"
                subtitle={`11 entity tables (12 total incl. schema_migrations) • Integrity: ${health?.sqlite_integrity_check?.integrity_ok !== false ? 'OK' : 'FAILED'} • Agent runs: ${health?.agent_execution_health?.total_executions ?? 0}`}
                icon={Database}
              />
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-2.5 text-xs">
                {Object.entries(sqliteDb.table_counts).map(([tbl, cnt]) => (
                  <div key={tbl} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50">
                    <div className="font-mono text-[11px] text-slate-500 truncate">{tbl}</div>
                    <div className="text-sm font-semibold text-slate-900 tabular-nums mt-0.5">{cnt}</div>
                  </div>
                ))}
              </div>
            </Card>
          )}

          {/* Inference Latency & Shadow Queue */}
          <Card>
            <CardHeader title="World Model Inference Latency & Shadow Queue Health" icon={Cpu} />
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <div className="text-slate-500">Pipeline Mean Latency (k=1,3,5)</div>
                <div className="mt-1 font-semibold text-slate-900 tabular-nums">
                  {optMap.pipeline_prod_k135_mean_ms?.after ?? 'N/A'} ms
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500">Before opt: {optMap.pipeline_prod_k135_mean_ms?.before ?? 'N/A'} ms</div>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <div className="text-slate-500">Production Throughput</div>
                <div className="mt-1 font-semibold text-blue-700 tabular-nums">
                  {optMap.pipeline_prod_throughput?.after ?? 'N/A'} states/s
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500">Cold start: {optMap.cold_start_ms?.after ?? 'N/A'} ms</div>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <div className="text-slate-500">Shadow Observer Queue</div>
                <div className="mt-1 font-semibold text-slate-900 tabular-nums">
                  {shadowHealth.enabled ? 'ENABLED' : 'DISABLED'} • Depth {shadowStats.queue_depth ?? 0}
                </div>
                <div className="mt-0.5 text-[11px] text-slate-500">Drops: {shadowStats.dropped_evaluations ?? 0} • Delayed: {shadowStats.delayed_evaluations ?? 0}</div>
              </div>
              <div className="p-3 rounded-xl border border-slate-200 bg-slate-50">
                <div className="text-slate-500">Candidate C Status</div>
                <div className="mt-1 font-semibold text-amber-700">SHADOW ONLY / NOT PROMOTED</div>
                <div className="mt-0.5 text-[11px] text-slate-500">Aligned comparisons: {shadowStats.aligned_comparisons ?? 0}</div>
              </div>
            </div>
          </Card>

          <ShadowWorkerHealthCard refreshSignal={refreshSignal} />

          <Card>
            <CardHeader title="Recent System Errors & High-Severity Alerts" icon={ShieldCheck} />
            {(health?.recent_errors_and_alerts || []).length === 0 ? (
              <EmptyState title="Zero Runtime Errors Recorded" description="Streaming engine and API workers are operating cleanly." />
            ) : (
              <div className="space-y-2 text-xs">
                {health.recent_errors_and_alerts.map((e, i) => (
                  <div key={i} className="p-2.5 rounded-lg border border-red-200 bg-red-50/50 flex justify-between gap-2">
                    <div>
                      <strong className="font-mono text-red-800">{e.event_type}</strong>: {JSON.stringify(e.data)}
                    </div>
                    <span className="text-slate-400 shrink-0">{formatTimestamp(e.timestamp)}</span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </>
      )}
    </div>
  );
}
