import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

function decisionTone(d) {
  if (d === 'READY') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (d === 'DEGRADED' || d === 'PAUSED_RESOURCE_GUARD') return 'bg-amber-50 text-amber-800 border-amber-200';
  if (String(d).startsWith('BLOCKED_')) return 'bg-red-50 text-red-700 border-red-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function ResourceMonitorPage({ refreshSignal }) {
  const [snap, setSnap] = useState(null);
  const [profiles, setProfiles] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [r, p] = await Promise.all([
        apiFetch('/api/v3/foundation/resources'),
        apiFetch('/api/v3/foundation/resource-profiles'),
      ]);
      setSnap(r);
      setProfiles(p?.items || []);
    } catch (err) {
      setError(err?.message || 'Failed to load resource snapshot.');
    }
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      load();
    }, 10000);
    return () => clearInterval(id);
  }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Resource Monitor</h1>
          <p className="text-xs text-slate-500">Lightweight measured telemetry &amp; workload readiness guards (never kills user processes)</p>
        </div>
        <button type="button" onClick={load} className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50">
          Refresh Snapshot
        </button>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">RAM Free / Total</div>
          <div className="text-xl font-semibold mt-1">{snap?.available_ram_gb ?? '—'} / {snap?.total_ram_gb ?? '—'} GB</div>
          <div className="text-xs text-slate-500 mt-1">Utilization: {snap?.ram_percent ?? '—'}%</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">CPU / Backend RSS</div>
          <div className="text-xl font-semibold mt-1">{snap?.cpu_percent ?? '—'}%</div>
          <div className="text-xs text-slate-500 mt-1">RSS: {snap?.process_rss_mb ?? '—'} MB • Cores: {snap?.physical_cores ?? '—'}/{snap?.logical_cores ?? '—'}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Disk Free (Sys / Data)</div>
          <div className="text-xl font-semibold mt-1">{snap?.system_drive_free_gb ?? '—'} / {snap?.dataset_drive_free_gb ?? '—'} GB</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">GPU Status</div>
          <div className="text-sm font-semibold mt-1">{snap?.gpu?.available ? snap.gpu.name : 'Unavailable'}</div>
          <div className="text-xs text-slate-500 mt-1">
            {snap?.gpu?.available ? `${snap.gpu.memory_free_mb} / ${snap.gpu.memory_total_mb} MiB free` : (snap?.gpu?.reason || 'No CUDA GPU detected')}
          </div>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60">
              <th className="py-2.5 px-3">Workload Profile</th>
              <th className="py-2.5 px-3">Decision</th>
              <th className="py-2.5 px-3">Required RAM / Sys Disk</th>
              <th className="py-2.5 px-3">Reason &amp; Recommendation</th>
            </tr>
          </thead>
          <tbody>
            {profiles.map((p) => (
              <tr key={p.profile_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-medium text-slate-900">{p.profile_id}</td>
                <td className="py-2 px-3">
                  <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${decisionTone(p.decision)}`}>{p.decision}</span>
                </td>
                <td className="py-2 px-3 tabular-nums text-slate-600">{p.required?.min_free_ram_gb} GB / {p.required?.min_system_disk_gb} GB</td>
                <td className="py-2 px-3 text-slate-600">{p.reason} {p.recommended_action !== 'Proceed normally.' ? `→ ${p.recommended_action}` : ''}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
