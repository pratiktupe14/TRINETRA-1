import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AnalyticalQueryExplorerPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [selected, setSelected] = useState('');
  const [groupCol, setGroupCol] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async (rel, grp) => {
    setError('');
    try {
      const params = new URLSearchParams();
      if (rel) params.set('relative_path', rel);
      if (grp) params.set('group_col', grp);
      const q = params.toString() ? `?${params.toString()}` : '';
      const r = await apiFetch(`/api/v3/data-engineering/analytics/summary${q}`);
      setData(r);
      if (!rel && r?.selected) setSelected(r.selected);
    } catch (e) {
      setError(e?.message || 'Failed to execute bounded DuckDB summary.');
    }
  }, []);

  useEffect(() => { load(selected, groupCol); }, [load, selected, groupCol, refreshSignal]);

  const cols = data?.summary?.columns || [];
  const artifacts = data?.available_artifacts || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Analytical Query Explorer</h1>
          <p className="text-xs text-slate-500">Bounded DuckDB read-only Parquet summaries (256 MB RAM, 2 threads) • Zero arbitrary SQL</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <select value={selected} onChange={(e) => { setSelected(e.target.value); setGroupCol(''); }} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs text-slate-700">
            {artifacts.map((a) => <option key={a} value={a}>{a}</option>)}
          </select>
          <select value={groupCol} onChange={(e) => setGroupCol(e.target.value)} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs text-slate-700">
            <option value="">Group by column (optional)</option>
            {cols.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
          </select>
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {data?.summary && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Row Count</div><div className="text-2xl font-semibold mt-1">{data.summary.row_count.toLocaleString()}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Columns</div><div className="text-2xl font-semibold mt-1">{data.summary.column_count}</div></div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">DuckDB Latency</div><div className="text-2xl font-semibold mt-1">{data.summary.latency_ms} ms</div></div>
        </div>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Schema ({cols.length} columns)</div>
          <table className="w-full text-xs">
            <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Column</th><th className="py-2 px-3">DuckDB Type</th></tr></thead>
            <tbody>{cols.map((c) => <tr key={c.name} className="border-b border-slate-100 last:border-0"><td className="py-2 px-3 font-mono text-[11px] text-slate-900">{c.name}</td><td className="py-2 px-3 text-slate-600">{c.type}</td></tr>)}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Polars Group Summary {groupCol ? `(${groupCol})` : ''}</div>
          <table className="w-full text-xs">
            <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Value</th><th className="py-2 px-3">Count</th></tr></thead>
            <tbody>
              {(data?.groups || []).length === 0 ? (
                <tr><td colSpan={2} className="py-4 px-3 text-slate-500 text-center">Select a group-by column to inspect distribution.</td></tr>
              ) : data.groups.map((g, idx) => (
                <tr key={idx} className="border-b border-slate-100 last:border-0">
                  <td className="py-2 px-3 font-mono text-[11px] text-slate-900">{String(g[groupCol] ?? 'NULL')}</td>
                  <td className="py-2 px-3 text-slate-700">{g.len}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
