import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiAppHealthPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setItems((await apiFetch('/api/v3/endpoint-intelligence/applications'))?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load application health.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Application Health Monitor</h1><p className="text-xs text-slate-500">Owned applications &amp; TRINETRA test fixtures • Zero automatic restarts</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {items.map((a) => (
          <div key={a.obs_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1">
            <div className="flex justify-between"><span className="font-mono font-semibold">{a.app_name}</span><span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 text-[10px] font-semibold">{a.health_state}</span></div>
            <div>CPU: {a.cpu_percent ?? '-'}% • Memory: {a.memory_mb ?? '-'} MB</div>
            <div className="text-[11px] text-slate-400">auto_restart_enabled=false • {a.observed_at}</div>
          </div>
        ))}
        {items.length === 0 && <div className="p-4 bg-white rounded-xl border border-slate-200 text-xs text-slate-400">No application observations recorded yet.</div>}
      </div>
    </div>
  );
}
