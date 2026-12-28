import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

export default function AnalyticalStoragePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/storage/analytics/summary')); } catch (e) { setError(e?.message || 'Error'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Analytical Storage (DuckDB)</h1>
        <p className="text-xs text-slate-500">Approved registry metadata aggregations • No arbitrary SQL • Parquet planned (Phase 9.0D)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Status / Mode</div><div className="text-sm font-semibold mt-1">{data?.status || '—'} ({data?.mode || '—'})</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Entries</div><div className="text-xl font-semibold mt-1">{data?.total_entries ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Query Latency</div><div className="text-xl font-semibold mt-1">{data?.latency_ms != null ? `${data.latency_ms} ms` : '—'}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Limits</div><div className="text-sm font-semibold mt-1">{data?.memory_limit || '—'} • {data?.threads ?? '—'} threads</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Category</th><th className="py-2 px-3">Count</th><th className="py-2 px-3">Cataloged Size</th></tr></thead>
          <tbody>
            {(data?.by_category || []).map((r) => (
              <tr key={r.category} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-medium text-slate-900">{r.category}</td>
                <td className="py-2 px-3 tabular-nums">{r.count}</td>
                <td className="py-2 px-3 tabular-nums">{formatBytes(r.size_bytes)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
