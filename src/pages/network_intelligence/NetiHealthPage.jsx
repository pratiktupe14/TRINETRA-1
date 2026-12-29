import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiHealthPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/health'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load health snapshots.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Network Health Intelligence</h1>
        <p className="text-xs text-slate-500">Operational health states explicitly separated from security attack claims</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        {items.map((h) => (
          <div key={h.snapshot_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
            <div className="flex justify-between items-center gap-2">
              <span className="font-mono text-sm font-semibold text-slate-900">{h.source_id}</span>
              <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-mono">{h.state}</span>
            </div>
            <div className="text-xs text-slate-600 font-mono">Flows: {h.metrics?.total_flows ?? '—'} • Windows: {h.metrics?.windows_evaluated ?? '—'} • Attack inferred: {String(h.metrics?.attack_inferred_from_health ?? false)}</div>
            <ul className="list-disc pl-4 text-xs text-slate-600 space-y-1">
              {(h.findings || []).map((f, i) => <li key={i}>{f}</li>)}
            </ul>
          </div>
        ))}
      </div>
    </div>
  );
}
