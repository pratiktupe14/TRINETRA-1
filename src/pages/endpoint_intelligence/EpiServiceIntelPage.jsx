import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiServiceIntelPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setItems((await apiFetch('/api/v3/endpoint-intelligence/services'))?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load service health.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Service Health Intelligence</h1><p className="text-xs text-slate-500">Read-only service availability &amp; startup metadata • Zero service restarts or config edits</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200"><tr><th className="p-3">Service</th><th className="p-3">Display Name</th><th className="p-3">Status</th><th className="p-3">Start Type</th><th className="p-3">Health</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((s) => (
              <tr key={s.obs_id}><td className="p-3 font-mono">{s.service_name}</td><td className="p-3">{s.display_name}</td><td className="p-3 font-mono">{s.status}</td><td className="p-3">{s.start_type}</td><td className="p-3"><span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${s.health_state === 'HEALTHY' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>{s.health_state}</span></td></tr>
            ))}
            {items.length === 0 && <tr><td colSpan={5} className="p-4 text-center text-slate-400">No service observations collected yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
