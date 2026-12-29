import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiDnsIntelligencePage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/dns'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load DNS intelligence.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">DNS Aggregate Intelligence</h1>
        <p className="text-xs text-slate-500">LANL DNS bounded window aggregates • Response codes / NXDOMAIN are NOT fabricated when absent</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Window</th><th className="px-3 py-2">Source</th><th className="px-3 py-2">Queries</th><th className="px-3 py-2">Unique Sources</th><th className="px-3 py-2">Resolved Targets</th><th className="px-3 py-2">Failure Ratio</th><th className="px-3 py-2">Notes</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((d) => (
              <tr key={d.agg_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{d.window_label}</td>
                <td className="px-3 py-2 font-mono">{d.source_id}</td>
                <td className="px-3 py-2 font-mono">{d.query_count}</td>
                <td className="px-3 py-2 font-mono">{d.unique_sources}</td>
                <td className="px-3 py-2 font-mono">{d.unique_resolved_targets}</td>
                <td className="px-3 py-2 font-mono">{d.failure_ratio === null ? 'N/A (no rcode)' : d.failure_ratio}</td>
                <td className="px-3 py-2 text-[11px] text-slate-500">{d.details?.note || '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
