import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiResourceMonitorPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setItems((await apiFetch('/api/v3/endpoint-intelligence/resources'))?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load resource samples.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Live Resource Monitor</h1><p className="text-xs text-slate-500">Authorized psutil telemetry summaries • Zero fabricated sensor values</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200"><tr><th className="p-3">Timestamp</th><th className="p-3">CPU %</th><th className="p-3">RAM %</th><th className="p-3">RAM Free</th><th className="p-3">Disk C: Free</th><th className="p-3">Disk D: Free</th><th className="p-3">Battery</th><th className="p-3">Status</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((r) => (
              <tr key={r.sample_id}><td className="p-3 font-mono">{r.observed_at}</td><td className="p-3 font-semibold">{r.cpu_percent}%</td><td className="p-3">{r.ram_used_percent}%</td><td className="p-3">{r.ram_available_gb} GB</td><td className="p-3">{r.disk_c_free_gb ?? '-'} GB</td><td className="p-3">{r.disk_d_free_gb ?? '-'} GB</td><td className="p-3">{r.battery_percent != null ? `${r.battery_percent}%` : 'N/A'}</td><td className="p-3 font-mono text-[10px]">{r.status}</td></tr>
            ))}
            {items.length === 0 && <tr><td colSpan={8} className="p-4 text-center text-slate-400">No resource samples recorded yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
