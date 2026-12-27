import React, { useCallback, useEffect, useState } from 'react';
import { Bot, Clock, Cpu, RefreshCw, ShieldCheck } from 'lucide-react';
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
import { OfflineCyberHealSimSection } from '../components/ShadowIntelligencePanels';
import { apiFetch, formatTimestamp } from '../utils/api';

const parseSafe = (val) => {
  if (!val) return {};
  if (typeof val === 'string') {
    try { return JSON.parse(val); } catch { return { raw: val }; }
  }
  return val;
};

export default function AgentCommandCentrePage({ onNavigate, refreshSignal }) {
  const [data, setData] = useState(null);
  const [execData, setExecData] = useState(null);
  const [rlmIntel, setRlmIntel] = useState(null);
  const [loading, setLoading] = useState(true);
  const [selectedExecution, setSelectedExecution] = useState(null);
  const [error, setError] = useState(null);

  const loadAgents = useCallback(async () => {
    try {
      const [agentsRes, execRes, rlmRes] = await Promise.all([
        apiFetch('/api/v1/dashboard/agents'),
        apiFetch('/api/v1/dashboard/agent-executions?limit=200').catch(() => ({ agent_executions: [] })),
        apiFetch('/api/v1/rlm/intelligence').catch(() => null),
      ]);
      setData(agentsRes);
      setExecData(execRes);
      if (rlmRes) setRlmIntel(rlmRes);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAgents();
  }, [loadAgents, refreshSignal]);

  const agents = data?.agents || [];
  const persistedExecs = execData?.agent_executions || [];
  const totalInvocations = persistedExecs.length || agents.reduce((acc, a) => acc + Number(a.telemetry?.invocations || 0), 0);

  // Aggregate real DB execution stats per agent_id
  const statsByAgent = {};
  persistedExecs.forEach((row) => {
    const key = String(row.agent_id || row.agent_name || '');
    if (!key) return;
    if (!statsByAgent[key]) statsByAgent[key] = { count: 0, totalMs: 0 };
    statsByAgent[key].count += 1;
    statsByAgent[key].totalMs += Number(row.duration_ms || 0);
  });

  const enrichedAgents = agents.map((ag, idx) => {
    const label = ag.id || ag.class_name || ag.name || `Agent-${idx + 1}`;
    const shortKey = label.replace('Agent', '');
    const st = statsByAgent[label] || statsByAgent[shortKey] || { count: Number(ag.telemetry?.invocations || 0), totalMs: 0 };
    const meanMs = st.count > 0 && st.totalMs > 0 ? (st.totalMs / st.count).toFixed(2) : null;
    return {
      ...ag,
      displayName: label,
      stageOrder: ag.order ?? ag.stage_order ?? idx + 1,
      statusText: ag.status || (Number(ag.telemetry?.failures || 0) > 0 ? 'DEGRADED' : 'ACTIVE'),
      db_invocations: Math.max(st.count, Number(ag.telemetry?.invocations || 0)),
      mean_duration_ms: meanMs,
    };
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">AI Agent Command Centre</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Deterministic 11-agent CyberHeal + 2 orchestrator topology backed by real SQLite agent execution timings and structured step evidence.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={loadAgents}>
          <RefreshCw size={13} /> Refresh Agents
        </Button>
      </div>

      <ErrorBanner error={error} onRetry={loadAgents} />

      <NoticeBanner tone="blue" icon={ShieldCheck} title="Deterministic Offline Multi-Agent Architecture (Zero External LLM)">
        All CyberHeal agents run deterministically offline under <code>SAFE_MODE=True</code> with explicit evidence-separation, authoritative Guardian checks, isolated simulation, and hash-linked SQLite persistence.
      </NoticeBanner>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <KpiCard label="Registered Agents" value={`${agents.length}`} subtext="LangGraph + Orchestrators" icon={Bot} tone="blue" />
        <KpiCard label="Persisted Step Runs" value={totalInvocations} subtext="Recorded in SQLite agent_executions" icon={Cpu} tone="emerald" />
        <KpiCard
          label="Mean Agent Step"
          value={persistedExecs.length ? `${(persistedExecs.reduce((a, b) => a + Number(b.duration_ms || 0), 0) / persistedExecs.length).toFixed(2)} ms` : '0.00 ms'}
          subtext="Deterministic CPU latency"
          icon={Clock}
          tone="slate"
        />
        <KpiCard label="Execution Mode" value="SAFE_MODE=True" subtext="Offline Simulation Only" icon={ShieldCheck} tone="emerald" />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3">
        {enrichedAgents.map((ag) => (
          <Card key={ag.displayName}>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <div className="w-7 h-7 rounded-lg bg-blue-50 border border-blue-200 flex items-center justify-center text-blue-600 text-xs font-mono font-bold">
                  {ag.stageOrder}
                </div>
                <div>
                  <div className="text-xs font-semibold text-slate-900">{ag.displayName}</div>
                  <div className="text-[11px] text-slate-500">{ag.role}</div>
                </div>
              </div>
              <StatusBadge status={ag.statusText} />
            </div>
            <p className="text-xs text-slate-600 mt-2.5 leading-relaxed">{ag.description}</p>
            <div className="mt-3 pt-2.5 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
              <span>Runs: <strong className="text-slate-800 tabular-nums">{ag.db_invocations}</strong></span>
              <span>Avg: <strong className="font-mono text-slate-800">{ag.mean_duration_ms ? `${ag.mean_duration_ms} ms` : 'Ready'}</strong></span>
            </div>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Card className="lg:col-span-8">
          <CardHeader title={`Persisted Agent Execution Log (${persistedExecs.length})`} subtitle="Select any execution step to inspect structured inputs & outputs" />
          {loading && !data ? (
            <SkeletonTable rows={6} />
          ) : (
            <DataTable
              rows={persistedExecs}
              rowKey={(r) => r.execution_id || r.id}
              selectedRowKey={selectedExecution?.execution_id || selectedExecution?.id}
              onRowClick={(r) => setSelectedExecution(r)}
              pageSize={10}
              searchPlaceholder="Search agent, incident ID, decision..."
              columns={[
                { key: 'agent_id', label: 'Agent', render: (r) => <Badge tone="blue">{r.agent_id || r.agent_name}</Badge> },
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
                      className="font-mono text-blue-600 hover:underline font-medium"
                    >
                      {r.incident_id}
                    </button>
                  ),
                },
                { key: 'decision_reason', label: 'Step / Outcome', render: (r) => <span className="text-[11px] text-slate-700">{r.decision_reason || r.step_name || `Step #${r.step_order}`}</span> },
                { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
                { key: 'retry_attempt', label: 'Retry', render: (r) => <span className="font-mono text-[11px]">#{Number(r.retry_attempt || 0)}</span> },
                { key: 'duration_ms', label: 'Duration', render: (r) => <span className="font-mono tabular-nums">{Number(r.duration_ms || 0).toFixed(2)} ms</span> },
                { key: 'started_ts', label: 'Time', render: (r) => <span>{formatTimestamp(r.started_ts)}</span> },
              ]}
            />
          )}
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader title="Step Input / Output Inspector" subtitle="Persisted payload snapshot" />
          {!selectedExecution ? (
            <EmptyState title="Select a Step Row" description="Click any persisted agent execution row to inspect its structured input/output summary." />
          ) : (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between flex-wrap gap-1.5">
                <Badge tone="blue">{selectedExecution.agent_id || selectedExecution.agent_name}</Badge>
                <div className="flex items-center gap-1.5">
                  <Badge tone="neutral">Retry #{Number(selectedExecution.retry_attempt || 0)}</Badge>
                  <StatusBadge status={selectedExecution.status} />
                </div>
              </div>
              {selectedExecution.decision_reason && (
                <div className="p-2 rounded-lg bg-blue-50/50 border border-blue-200 text-[11px] text-slate-700">
                  <strong>Decision Summary:</strong> {selectedExecution.decision_reason}
                </div>
              )}
              {selectedExecution.error_info && (
                <div className="p-2 rounded-lg bg-red-50 border border-red-200 text-[11px] text-red-700 font-mono">
                  Error / Timeout: {selectedExecution.error_info}
                </div>
              )}
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                <div className="font-semibold text-slate-700 mb-1">Input Summary</div>
                <pre className="font-mono text-[10px] overflow-x-auto max-h-40">
                  {JSON.stringify(parseSafe(selectedExecution.input_ref_json || selectedExecution.input_summary_json), null, 2)}
                </pre>
              </div>
              <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                <div className="font-semibold text-slate-700 mb-1">Output Summary</div>
                <pre className="font-mono text-[10px] overflow-x-auto max-h-40">
                  {JSON.stringify(parseSafe(selectedExecution.output_ref_json || selectedExecution.output_summary_json), null, 2)}
                </pre>
              </div>
            </div>
          )}
        </Card>
      </div>

      <OfflineCyberHealSimSection refreshSignal={refreshSignal} />

      {rlmIntel && (
        <Card>
          <CardHeader
            title="Reflective Learning Agent & Governed Experience Intelligence"
            subtitle="Advisory incident experience retrieval & effectiveness tracking (autonomous weight/policy mutation forbidden)"
          />
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Eligible Experiences</div>
              <div className="font-mono font-semibold text-slate-900 mt-0.5">{rlmIntel.eligible_experiences} / {rlmIntel.total_experiences}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Rejected / Unverified Excluded</div>
              <div className="font-mono font-semibold text-amber-700 mt-0.5">{rlmIntel.rejected_experiences_count}</div>
            </div>
            <div className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
              <div className="text-slate-500">Advisory Recommendations</div>
              <div className="font-mono font-semibold text-slate-900 mt-0.5">{(rlmIntel.recommendations || []).length} ({rlmIntel.recommendation_status_counts?.PENDING_REVIEW ?? 0} pending)</div>
            </div>
            <div className="p-2.5 rounded-lg bg-emerald-50/50 border border-emerald-200">
              <div className="text-slate-500">Autonomous Mutation</div>
              <div className="font-mono font-semibold text-emerald-700 mt-0.5">{rlmIntel.autonomous_policy_mutation_forbidden ? 'DISABLED (SAFE)' : 'CHECK'}</div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
