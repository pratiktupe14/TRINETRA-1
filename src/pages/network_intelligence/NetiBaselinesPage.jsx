import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiBaselinesPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/baselines'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load baselines.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Causal Behavioural Baselines</h1>
        <p className="text-xs text-slate-500">Past-only median, MAD, EWMA & P95 baselines with warm-up gating (zero future leakage)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Scope</th><th className="px-3 py-2">Metric</th><th className="px-3 py-2">Samples</th><th className="px-3 py-2">Median</th><th className="px-3 py-2">MAD</th><th className="px-3 py-2">EWMA</th><th className="px-3 py-2">P95</th><th className="px-3 py-2">Frozen</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((b) => (
              <tr key={b.baseline_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{b.scope_id}</td>
                <td className="px-3 py-2 font-mono">{b.metric_name}</td>
                <td className="px-3 py-2 font-mono">{b.samples_count}</td>
                <td className="px-3 py-2 font-mono">{b.median_val ?? 'WARMING_UP'}</td>
                <td className="px-3 py-2 font-mono">{b.mad_val ?? '—'}</td>
                <td className="px-3 py-2 font-mono">{b.ewma_val ?? '—'}</td>
                <td className="px-3 py-2 font-mono">{b.p95_val ?? '—'}</td>
                <td className="px-3 py-2 font-mono">{b.frozen ? 'YES' : 'NO'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
