import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

function toneForStatus(status) {
  const s = String(status || '').toUpperCase();
  if (['HEALTHY', 'READY', 'VERIFIED', 'AVAILABLE', 'OPERATIONAL_READ_ONLY', 'OPERATIONAL_FIXTURE', 'COMPLETED'].includes(s)) {
    return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  }
  if (['DEGRADED', 'PARTIALLY_VERIFIED', 'SIMULATION_ONLY', 'RESEARCH_ONLY', 'UNCONFIRMED_DOWNLOAD', 'RUNNING'].includes(s)) {
    return 'bg-amber-50 text-amber-800 border-amber-200';
  }
  if (['RESOURCE_BLOCKED', 'BLOCKED_LOW_RAM', 'BLOCKED_LOW_STORAGE', 'CORRUPTED', 'FAILED', 'HOST_DISABLED', 'DESIGN_ONLY_DISABLED'].includes(s)) {
    return 'bg-red-50 text-red-700 border-red-200';
  }
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function PlatformOverviewPage({ refreshSignal }) {
  const [health, setHealth] = useState(null);
  const [resources, setResources] = useState(null);
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [h, r, e] = await Promise.all([
        apiFetch('/api/v3/foundation/health'),
        apiFetch('/api/v3/foundation/resources'),
        apiFetch('/api/v3/foundation/events?limit=12'),
      ]);
      setHealth(h);
      setResources(r);
      setEvents(e?.items || []);
    } catch (err) {
      setError(err?.message || 'Failed to load V3 platform overview.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  if (loading && !health) {
    return <div className="p-6 bg-white border border-slate-200 rounded-xl text-sm text-slate-500">Loading platform foundation status...</div>;
  }
  if (error) {
    return (
      <div className="p-4 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700 flex items-center justify-between gap-3">
        <span>{error}</span>
        <button type="button" onClick={load} className="px-3 py-1.5 rounded-lg bg-white border border-red-300 text-xs font-medium hover:bg-red-50">Retry</button>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Platform Foundation Overview</h1>
          <p className="text-xs text-slate-500">
            TRINETRA {health?.version || 'v3'} (Phase {health?.phase || '9.0B'}) • SAFE_MODE={String(health?.safe_mode ?? true)} • Host Writes Disabled
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${toneForStatus(health?.status)}`}>
            {health?.status || 'UNKNOWN'}
          </span>
          <button type="button" onClick={load} className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50">
            Refresh
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Recognized Datasets</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1">{health?.datasets_total ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">Available: {health?.datasets_available ?? 0} • Missing: {health?.datasets_missing ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Capabilities</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1">{health?.capabilities_total ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">Operational: {health?.capabilities_operational ?? 0} • Disabled: {health?.capabilities_disabled ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Free RAM / Sys Disk</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1">
            {resources?.available_ram_gb != null ? `${resources.available_ram_gb} GB` : 'UNKNOWN'}
          </div>
          <div className="text-xs text-slate-500 mt-1">
            System drive free: {resources?.system_drive_free_gb != null ? `${resources.system_drive_free_gb} GB` : 'UNKNOWN'}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] font-medium text-slate-500 uppercase">Active Jobs</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1">{health?.active_jobs ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">GPU: {resources?.gpu?.available ? resources.gpu.name : 'Unavailable'}</div>
        </div>
      </div>

      {Array.isArray(health?.warnings) && health.warnings.length > 0 && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4">
          <div className="text-xs font-semibold text-amber-900 uppercase mb-1.5">Active Warnings</div>
          <ul className="list-disc pl-4 space-y-1 text-xs text-amber-800">
            {health.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="text-xs font-semibold text-slate-700 uppercase mb-2">Recent Foundation Events</div>
        {events.length === 0 ? (
          <div className="text-xs text-slate-500 py-4 text-center">No bounded foundation jobs or events recorded yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="text-left text-slate-500 border-b border-slate-100">
                  <th className="py-2 pr-3">Time (UTC)</th>
                  <th className="py-2 pr-3">Event</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Job</th>
                </tr>
              </thead>
              <tbody>
                {events.map((ev, idx) => (
                  <tr key={idx} className="border-b border-slate-50 last:border-0">
                    <td className="py-2 pr-3 text-slate-500 whitespace-nowrap">{ev.timestamp}</td>
                    <td className="py-2 pr-3 font-medium text-slate-800">{ev.event_type}</td>
                    <td className="py-2 pr-3">
                      <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${toneForStatus(ev.status)}`}>{ev.status}</span>
                    </td>
                    <td className="py-2 text-slate-500 font-mono">{ev.job_id || '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
