import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiProcessIntelPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [authNeeded, setAuthNeeded] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError(''); setAuthNeeded(false);
    try { setItems((await apiFetch('/api/v3/endpoint-intelligence/processes'))?.items || []); }
    catch (e) {
      if (String(e?.message || '').includes('401') || String(e?.message || '').toLowerCase().includes('token')) setAuthNeeded(true);
      else setError(e?.message || 'Failed to load process intelligence.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Process Intelligence (Metadata Only)</h1><p className="text-xs text-slate-500">Zero command lines, zero memory inspection, zero process termination • Protected by operator token</p></div>
      {authNeeded && <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-800">Local operator token required to read process metadata (HTTP 401 enforced). Click Unlock in the top bar to authorize.</div>}
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200"><tr><th className="p-3">Stable Key</th><th className="p-3">PID / PPID</th><th className="p-3">Name</th><th className="p-3">Memory MB</th><th className="p-3">Threads</th><th className="p-3">Status</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((p) => (
              <tr key={p.obs_id}><td className="p-3 font-mono text-[10px]">{p.process_key}</td><td className="p-3 font-mono">{p.pid} / {p.ppid ?? '-'}</td><td className="p-3 font-medium">{p.name}</td><td className="p-3">{p.memory_mb ?? '-'}</td><td className="p-3">{p.num_threads ?? '-'}</td><td className="p-3 font-mono text-[10px]">{p.status}</td></tr>
            ))}
            {items.length === 0 && !authNeeded && <tr><td colSpan={6} className="p-4 text-center text-slate-400">No process observations stored yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
