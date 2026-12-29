import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiFileIntegrityPage({ refreshSignal }) {
  const [data, setData] = useState({ baselines: [], events: [] });
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/endpoint-intelligence/file-integrity')); }
    catch (e) { setError(e?.message || 'Failed to load FIM data.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">File Integrity Centre</h1><p className="text-xs text-slate-500">Allowlisted SHA-256 hash monitoring only • Symlinks, credentials, cyberheal.db &amp; protected models refused</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h2 className="text-xs font-semibold uppercase text-slate-600 mb-2">Baselines ({data.baselines.length})</h2>
          <div className="space-y-2 text-xs">
            {data.baselines.map((b) => <div key={b.baseline_id} className="p-2 rounded border border-slate-100"><div className="font-mono font-semibold">{b.baseline_id}</div><div className="text-slate-500">{b.file_count} files • v{b.version} • {b.created_at}</div></div>)}
            {data.baselines.length === 0 && <div className="text-slate-400">No FIM baselines created yet.</div>}
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <h2 className="text-xs font-semibold uppercase text-slate-600 mb-2">Integrity Drift Events ({data.events.length})</h2>
          <div className="space-y-2 text-xs">
            {data.events.map((ev) => <div key={ev.fim_event_id} className="p-2 rounded border border-slate-100 flex justify-between"><span className="font-mono">{ev.rel_path}</span><span className="px-2 py-0.5 rounded bg-amber-50 text-amber-800 text-[10px] font-mono">{ev.change_type}</span></div>)}
            {data.events.length === 0 && <div className="text-slate-400">No drift events detected.</div>}
          </div>
        </div>
      </div>
    </div>
  );
}
