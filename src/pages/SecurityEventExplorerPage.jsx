import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { ChevronDown, ChevronRight, Download, FileSearch, RefreshCw } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorBanner,
  SeverityBadge,
  SkeletonTable,
} from '../components/ui/Primitives';
import { apiFetch, exportDataToJson, exportRowsToCsv, formatTimestamp } from '../utils/api';

export default function SecurityEventExplorerPage({ onNavigate, refreshSignal }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [expandedId, setExpandedId] = useState(null);
  const [visibleLimit, setVisibleLimit] = useState(120);
  const [error, setError] = useState(null);

  const loadEvents = useCallback(async () => {
    try {
      const res = await apiFetch('/api/v1/dashboard/events?limit=400');
      setData(res);
      setError(null);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadEvents();
  }, [loadEvents, refreshSignal]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (data?.events || []).filter((ev) => {
      if (categoryFilter !== 'ALL' && ev.category !== categoryFilter) return false;
      if (severityFilter !== 'ALL' && String(ev.severity).toUpperCase() !== severityFilter) return false;
      if (!q) return true;
      return (
        String(ev.summary || '').toLowerCase().includes(q) ||
        String(ev.event_type || '').toLowerCase().includes(q) ||
        String(ev.actor || '').toLowerCase().includes(q) ||
        String(ev.incident_id || '').toLowerCase().includes(q) ||
        String(ev.host_ip || '').toLowerCase().includes(q)
      );
    });
  }, [data, query, categoryFilter, severityFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Security Event Explorer</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Searchable audit trail, streaming monitor telemetry, agent step logs, and blockchain anchor events.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={loadEvents}>
            <RefreshCw size={13} /> Refresh
          </Button>
          <Button variant="secondary" size="sm" disabled={filtered.length === 0} onClick={() => exportRowsToCsv('trinetra_security_events.csv', filtered)}>
            <Download size={13} /> CSV
          </Button>
          <Button variant="secondary" size="sm" disabled={filtered.length === 0} onClick={() => exportDataToJson('trinetra_security_events.json', filtered)}>
            <Download size={13} /> JSON
          </Button>
        </div>
      </div>

      <ErrorBanner error={error} onRetry={loadEvents} />

      <Card>
        <div className="flex flex-wrap items-center gap-3">
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by host IP, incident ID, actor, event type, summary..."
            className="flex-1 min-w-[240px] px-3 py-1.5 text-xs rounded-lg border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-500"
          />
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            aria-label="Filter by event category"
            className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-white"
          >
            <option value="ALL">All Categories</option>
            <option value="LIVE_SHADOW_OBSERVATION">LIVE_SHADOW_OBSERVATION</option>
            <option value="SHADOW_TELEMETRY">SHADOW_TELEMETRY</option>
            <option value="AUDIT_TRAIL">AUDIT_TRAIL</option>
            <option value="STREAMING_MONITOR">STREAMING_MONITOR</option>
            <option value="AGENT_EXECUTION">AGENT_EXECUTION</option>
            <option value="BLOCKCHAIN_ANCHOR">BLOCKCHAIN_ANCHOR</option>
          </select>
          <select
            value={severityFilter}
            onChange={(e) => setSeverityFilter(e.target.value)}
            aria-label="Filter by severity"
            className="px-2.5 py-1.5 text-xs rounded-lg border border-slate-200 bg-white"
          >
            <option value="ALL">All Severities</option>
            <option value="CRITICAL">CRITICAL</option>
            <option value="HIGH">HIGH</option>
            <option value="WARNING">WARNING</option>
            <option value="INFO">INFO</option>
          </select>
        </div>
      </Card>

      <Card>
        <CardHeader title={`Event Records (${filtered.length})`} subtitle="Click any event row to expand structured JSON payload" icon={FileSearch} />
        {loading && !data ? (
          <SkeletonTable rows={8} />
        ) : filtered.length === 0 ? (
          <EmptyState title="No Matching Events" description="Adjust filters or run PCAP replay / incident workflow to record new events." />
        ) : (
          <>
          <div className="divide-y divide-slate-100">
            {filtered.slice(0, visibleLimit).map((ev) => {
              const isOpen = expandedId === ev.id;
              return (
                <div key={ev.id} className="py-2.5">
                  <button
                    type="button"
                    onClick={() => setExpandedId(isOpen ? null : ev.id)}
                    className="w-full flex items-start justify-between gap-3 text-left hover:bg-slate-50 p-1.5 rounded-lg"
                  >
                    <div className="flex items-start gap-2.5 min-w-0">
                      <span className="mt-0.5 text-slate-400">
                        {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                      </span>
                      <div className="min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <SeverityBadge severity={ev.severity} />
                          <Badge tone="neutral">{ev.category}</Badge>
                          <span className="font-mono text-[11px] font-semibold text-slate-800">{ev.event_type}</span>
                          {ev.incident_id && (
                            <span
                              onClick={(e) => {
                                e.stopPropagation();
                                onNavigate('incident_management', { incidentId: ev.incident_id });
                              }}
                              className="font-mono text-[11px] text-blue-600 hover:underline cursor-pointer"
                            >
                              {ev.incident_id}
                            </span>
                          )}
                          {ev.host_ip && <span className="font-mono text-[11px] text-slate-500">{ev.host_ip}</span>}
                        </div>
                        <div className="text-xs text-slate-700 mt-1 break-words">{ev.summary}</div>
                      </div>
                    </div>
                    <span className="text-[11px] text-slate-400 whitespace-nowrap shrink-0">
                      {formatTimestamp(ev.timestamp)}
                    </span>
                  </button>
                  {isOpen && (
                    <div className="mt-2 ml-6 p-3 rounded-lg bg-slate-50 border border-slate-200">
                      <pre className="text-[11px] font-mono text-slate-800 overflow-x-auto max-h-64">
                        {JSON.stringify(ev.payload, null, 2)}
                      </pre>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          {filtered.length > visibleLimit && (
            <div className="pt-3 flex items-center justify-between text-xs text-slate-500">
              <span>Showing {visibleLimit} of {filtered.length} events</span>
              <Button size="sm" variant="secondary" onClick={() => setVisibleLimit((v) => v + 120)}>
                Load more events
              </Button>
            </div>
          )}
          </>
        )}
      </Card>
    </div>
  );
}
