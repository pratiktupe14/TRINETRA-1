import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../utils/api';

export default function IdiDataView({ title, subtitle, endpoint, columns, itemsKey = 'items', refreshSignal = 0, badge, emptyText = 'No records available yet.' }) {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch(endpoint);
      const list = Array.isArray(r) ? r : (r?.[itemsKey] || []);
      setRows(list);
    } catch (e) {
      setError(e?.message || `Failed to load ${title}.`);
    }
  }, [endpoint, itemsKey, title]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const filtered = search.trim()
    ? rows.filter((row) => JSON.stringify(row).toLowerCase().includes(search.trim().toLowerCase()))
    : rows;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">{title}</h1>
          <p className="text-xs text-slate-500">{subtitle}</p>
        </div>
        <div className="flex items-center gap-2">
          {badge && <span className="px-2.5 py-1 rounded-full border border-slate-200 bg-slate-100 text-slate-700 text-[11px] font-mono">{badge}</span>}
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Filter..." className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white w-40" />
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr>{columns.map((c) => <th key={c.key} className="px-3 py-2 whitespace-nowrap">{c.label}</th>)}</tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.length === 0 ? (
              <tr><td colSpan={columns.length} className="px-3 py-6 text-center text-slate-400">{emptyText}</td></tr>
            ) : (
              filtered.map((row, idx) => (
                <tr key={idx} className="hover:bg-slate-50">
                  {columns.map((c) => {
                    const val = c.render ? c.render(row) : row[c.key];
                    const txt = val === null || val === undefined || val === '' ? '—' : (typeof val === 'object' ? JSON.stringify(val) : String(val));
                    return <td key={c.key} className="px-3 py-2 font-mono text-[11px] text-slate-700 max-w-xs truncate" title={txt}>{txt}</td>;
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
      <div className="text-[11px] text-slate-500">Showing {filtered.length} of {rows.length} record(s) • SAFE_MODE=True • Pseudonymous metadata only</div>
    </div>
  );
}
