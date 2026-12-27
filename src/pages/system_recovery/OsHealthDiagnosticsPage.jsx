import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function OsHealthDiagnosticsPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        setData(await apiFetch('/api/v1/system-recovery/overview'));
      } catch (e) {
        setError(e?.message || 'Failed to load OS health overview');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading OS health &amp; diagnostics…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  const h = data?.latest_health || {};
  const providers = Array.isArray(data?.providers) ? data.providers : [];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">OS Health &amp; Diagnostics</h1>
        <p className="text-xs text-slate-500">
          Read-only Windows telemetry &amp; capability discovery • SAFE_MODE=True • Physical-host OS repair disabled ({data?.os_repair_lab_status})
        </p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Overall Health</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{h.overall_health || 'UNKNOWN'}</div>
          <div className="text-[11px] text-slate-500 mt-1">{h.os_name} {h.os_build}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">CPU / RAM</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{h.cpu_percent ?? '—'}% / {h.ram_percent ?? '—'}%</div>
          <div className="text-[11px] text-slate-500 mt-1">{h.ram_available_gb ?? '—'} / {h.ram_total_gb ?? '—'} GB free</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Services Running</div>
          <div className="text-xl font-semibold text-slate-900 mt-1">{h.services_running ?? 0} / {h.services_total ?? 0}</div>
          <div className="text-[11px] text-slate-500 mt-1">Stopped auto: {(h.services_stopped_auto || []).length}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs text-slate-500 uppercase">Windows Update</div>
          <div className="text-sm font-semibold text-slate-900 mt-2">{h.windows_update_status || 'UNKNOWN'}</div>
          <div className="text-[11px] text-slate-500 mt-1">Event errors: {h.recent_event_errors_count ?? 0}</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <h2 className="text-sm font-semibold text-slate-900 mb-3">Diagnostic Provider Capability Matrix</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-600 uppercase">
              <tr>
                <th className="px-3 py-2">Provider</th>
                <th className="px-3 py-2">Category</th>
                <th className="px-3 py-2">Capability</th>
                <th className="px-3 py-2">Host Repair</th>
                <th className="px-3 py-2">Notes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {providers.map((p) => (
                <tr key={p.provider_id}>
                  <td className="px-3 py-2 font-medium text-slate-900">{p.provider_name}</td>
                  <td className="px-3 py-2 text-slate-600">{p.category}</td>
                  <td className="px-3 py-2">
                    <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${p.capability_state === 'AVAILABLE' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>
                      {p.capability_state}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-slate-600">{String(p.repair_enabled_on_host)}</td>
                  <td className="px-3 py-2 text-slate-500">{p.notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
