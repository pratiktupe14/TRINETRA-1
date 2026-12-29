import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiFlowWindowsPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [winS, setWinS] = useState('300');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const qs = winS ? `?window_seconds=${encodeURIComponent(winS)}&limit=60` : '?limit=60';
      const r = await apiFetch(`/api/v3/network-intelligence/windows${qs}`);
      setItems(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load flow windows.'); }
  }, [winS]);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Multi-Window Flow Intelligence</h1>
          <p className="text-xs text-slate-500">Aggregated metadata windows across 10s, 60s, 300s, 900s, and 3600s horizons</p>
        </div>
        <select aria-label="Window size" value={winS} onChange={(e) => setWinS(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="">All windows</option>
          {[10, 60, 300, 900, 3600].map((v) => <option key={v} value={String(v)}>{v}s</option>)}
        </select>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Source</th><th className="px-3 py-2">Window</th><th className="px-3 py-2">Start</th><th className="px-3 py-2">Flows</th><th className="px-3 py-2">Packets</th><th className="px-3 py-2">Bytes</th><th className="px-3 py-2">Pairs</th><th className="px-3 py-2">Failure Ratio</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((w) => (
              <tr key={w.window_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{w.source_id}</td>
                <td className="px-3 py-2 font-mono">{w.window_seconds}s</td>
                <td className="px-3 py-2 font-mono text-[11px]">{w.window_start_iso || `t+${w.window_start_ts}s`}</td>
                <td className="px-3 py-2 font-mono">{w.flow_count}</td>
                <td className="px-3 py-2 font-mono">{w.total_packets ?? '—'}</td>
                <td className="px-3 py-2 font-mono">{w.total_bytes ?? '—'}</td>
                <td className="px-3 py-2 font-mono">{w.active_pairs}</td>
                <td className="px-3 py-2 font-mono">{w.failure_ratio === null ? 'N/A' : `${(w.failure_ratio * 100).toFixed(1)}%`}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
