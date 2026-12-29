import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiReplayStudioPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/replays'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load replay runs.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Bounded Replay Studio</h1>
        <p className="text-xs text-slate-500">Recorded bounded streaming runs • Deduplication, out-of-order tracking & window emission metrics</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Run ID</th><th className="px-3 py-2">Source</th><th className="px-3 py-2">Flows</th><th className="px-3 py-2">Duplicates Ignored</th><th className="px-3 py-2">Out of Order</th><th className="px-3 py-2">Windows</th><th className="px-3 py-2">Elapsed (ms)</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((r) => (
              <tr key={r.run_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{r.run_id}</td>
                <td className="px-3 py-2 font-mono">{r.source_id}</td>
                <td className="px-3 py-2 font-mono">{r.flows_processed}</td>
                <td className="px-3 py-2 font-mono">{r.duplicates_ignored}</td>
                <td className="px-3 py-2 font-mono">{r.out_of_order_count}</td>
                <td className="px-3 py-2 font-mono">{r.windows_emitted}</td>
                <td className="px-3 py-2 font-mono">{r.elapsed_ms}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
