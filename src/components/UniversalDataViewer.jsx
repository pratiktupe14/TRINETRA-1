import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../utils/api';

const DATASETS = ['devices', 'edges', 'windows', 'dns', 'anomalies', 'risks', 'sources', 'audit'];
const EXPORT_FMTS = ['csv', 'tsv', 'json', 'jsonl', 'parquet', 'xlsx', 'html', 'txt', 'pdf'];

export default function UniversalDataViewer({ initialDataset = 'devices', refreshSignal = 0 }) {
  const [dataset, setDataset] = useState(initialDataset);
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('');
  const [sortDesc, setSortDesc] = useState(false);
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ rows: [], total: 0, columns: [], column_stats: [] });
  const [formats, setFormats] = useState(null);
  const [statusMsg, setStatusMsg] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const qs = new URLSearchParams({
        dataset,
        search,
        sort_by: sortBy,
        sort_desc: String(sortDesc),
        page: String(page),
        page_size: '25',
      });
      const [d, f] = await Promise.all([
        apiFetch(`/api/v3/network-intelligence/viewer/data?${qs.toString()}`),
        apiFetch('/api/v3/network-intelligence/viewer/formats'),
      ]);
      setData(d || { rows: [], total: 0, columns: [], column_stats: [] });
      setFormats(f || null);
    } catch (e) {
      setError(e?.message || 'Failed to load viewer data.');
    }
  }, [dataset, search, sortBy, sortDesc, page]);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  const handleSort = (col) => {
    if (sortBy === col) setSortDesc((v) => !v);
    else {
      setSortBy(col);
      setSortDesc(false);
    }
    setPage(1);
  };

  const handleExport = async (fmt) => {
    setStatusMsg('');
    setError('');
    try {
      const res = await apiFetch('/api/v3/network-intelligence/viewer/export', {
        method: 'POST',
        body: JSON.stringify({ dataset, fmt, redact: true }),
      });
      if (res?.status === 'DEPENDENCY_MISSING') {
        setStatusMsg(`${fmt.toUpperCase()} unavailable: ${res.note || 'dependency missing'}`);
      } else {
        setStatusMsg(`Exported ${res?.row_count ?? 0} rows as ${fmt.toUpperCase()} (SHA-256: ${(res?.output_sha256 || '').slice(0, 12)}…)`);
      }
    } catch (e) {
      setError(e?.message || `Export (${fmt.toUpperCase()}) requires operator authorization.`);
    }
  };

  const cols = data.columns || [];
  const totalPages = Math.max(1, Math.ceil((data.total || 0) / 25));

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-3 justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="Select dataset"
            value={dataset}
            onChange={(e) => { setDataset(e.target.value); setPage(1); setSortBy(''); }}
            className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white text-slate-800"
          >
            {DATASETS.map((ds) => <option key={ds} value={ds}>{ds}</option>)}
          </select>
          <input
            aria-label="Search rows"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            placeholder="Filter rows..."
            className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white text-slate-800 w-48"
          />
          <span className="text-xs text-slate-500">{data.total || 0} rows</span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {EXPORT_FMTS.map((fmt) => {
            const st = formats?.export?.[fmt];
            const missing = st === 'DEPENDENCY_MISSING';
            return (
              <button
                key={fmt}
                type="button"
                onClick={() => handleExport(fmt)}
                className={`px-2 py-1 rounded border text-[11px] font-mono ${missing ? 'border-amber-200 bg-amber-50 text-amber-700' : 'border-slate-200 bg-slate-50 hover:bg-slate-100 text-slate-700'}`}
                title={missing ? `${fmt.toUpperCase()} dependency missing` : `Export ${fmt.toUpperCase()} (redacted & formula-safe)`}
              >
                {fmt.toUpperCase()}{missing ? ' *' : ''}
              </button>
            );
          })}
        </div>
      </div>

      {statusMsg && <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800">{statusMsg}</div>}
      {error && <div className="p-2.5 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase text-[10px]">
            <tr>
              {cols.map((c) => (
                <th key={c} onClick={() => handleSort(c)} className="px-3 py-2 cursor-pointer select-none whitespace-nowrap hover:bg-slate-100">
                  {c}{sortBy === c ? (sortDesc ? ' ↓' : ' ↑') : ''}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data.rows || []).length === 0 ? (
              <tr><td colSpan={Math.max(1, cols.length)} className="px-3 py-6 text-center text-slate-400">No rows match current filter.</td></tr>
            ) : (
              data.rows.map((r, i) => (
                <tr key={i} className="hover:bg-slate-50">
                  {cols.map((c) => {
                    const raw = r[c];
                    const txt = raw === null || raw === undefined ? '—' : (typeof raw === 'object' ? JSON.stringify(raw) : String(raw));
                    return <td key={c} className="px-3 py-2 font-mono text-[11px] text-slate-700 max-w-xs truncate" title={txt}>{txt}</td>;
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
        <span>Page {page} of {totalPages} • Formula-injection protection & XSS escaping enabled</span>
        <div className="flex gap-2">
          <button type="button" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40">Prev</button>
          <button type="button" disabled={page >= totalPages} onClick={() => setPage((p) => Math.min(totalPages, p + 1))} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40">Next</button>
        </div>
      </div>

      {(data.column_stats || []).length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-600 mb-2">Column Statistics</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 text-xs">
            {data.column_stats.slice(0, 12).map((s) => (
              <div key={s.column} className="p-2 rounded border border-slate-100 bg-slate-50">
                <div className="font-mono font-semibold text-slate-800 truncate">{s.column}</div>
                <div className="text-[11px] text-slate-500 mt-0.5">{s.inferred_type} • uniq {s.unique_count} • nulls {s.null_count}</div>
                {s.min !== undefined && <div className="text-[10px] font-mono text-slate-600">min {s.min} | avg {s.avg} | max {s.max}</div>}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
