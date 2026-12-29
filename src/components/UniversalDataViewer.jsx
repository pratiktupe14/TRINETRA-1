import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { apiFetch } from '../utils/api';

const DATASETS = ['devices', 'edges', 'windows', 'dns', 'anomalies', 'risks', 'sources', 'audit'];
const EXPORT_FMTS = ['csv', 'tsv', 'json', 'jsonl', 'parquet', 'xlsx', 'html', 'txt', 'pdf'];
const FILTER_OPS = ['contains', 'eq', 'gt', 'lt', 'is_null'];

export default function UniversalDataViewer({ initialDataset = 'devices', refreshSignal = 0 }) {
  const [dataset, setDataset] = useState(initialDataset);
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('');
  const [sortDesc, setSortDesc] = useState(false);
  const [filterCol, setFilterCol] = useState('');
  const [filterOp, setFilterOp] = useState('contains');
  const [filterVal, setFilterVal] = useState('');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ rows: [], total: 0, columns: [], all_columns: [], duplicate_count: 0, column_stats: [] });
  const [formats, setFormats] = useState(null);
  const [hiddenCols, setHiddenCols] = useState([]);
  const [exportOpen, setExportOpen] = useState(false);
  const [expFmt, setExpFmt] = useState('pdf');
  const [expRedact, setExpRedact] = useState(true);
  const [expHeaders, setExpHeaders] = useState(true);
  const [expDelim, setExpDelim] = useState(',');
  const [expEnc, setExpEnc] = useState('utf-8');
  const [expBusy, setExpBusy] = useState(false);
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
        filter_col: filterCol,
        filter_op: filterOp,
        filter_val: filterVal,
      });
      const [d, f] = await Promise.all([
        apiFetch(`/api/v3/network-intelligence/viewer/data?${qs.toString()}`),
        apiFetch('/api/v3/network-intelligence/viewer/formats'),
      ]);
      setData(d || { rows: [], total: 0, columns: [], all_columns: [], duplicate_count: 0, column_stats: [] });
      setFormats(f || null);
    } catch (e) {
      setError(e?.message || 'Failed to load viewer data.');
    }
  }, [dataset, search, sortBy, sortDesc, page, filterCol, filterOp, filterVal]);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  const allCols = data.all_columns?.length ? data.all_columns : (data.columns || []);
  const visibleCols = useMemo(() => allCols.filter((c) => !hiddenCols.includes(c)), [allCols, hiddenCols]);

  const handleSort = (col) => {
    if (sortBy === col) setSortDesc((v) => !v);
    else {
      setSortBy(col);
      setSortDesc(false);
    }
    setPage(1);
  };

  const toggleCol = (col) => {
    setHiddenCols((prev) => (prev.includes(col) ? prev.filter((c) => c !== col) : [...prev, col]));
  };

  const runExport = async () => {
    setExpBusy(true);
    setStatusMsg('');
    setError('');
    try {
      const res = await apiFetch('/api/v3/network-intelligence/viewer/export', {
        method: 'POST',
        body: JSON.stringify({
          dataset,
          fmt: expFmt,
          redact: expRedact,
          search,
          selected_columns: visibleCols.length ? visibleCols : null,
          include_headers: expHeaders,
          delimiter: expFmt === 'csv' ? expDelim : null,
          encoding: expEnc,
        }),
      });
      setExportOpen(false);
      setStatusMsg(
        `Exported ${res?.row_count ?? 0} rows as ${expFmt.toUpperCase()} • ID: ${res?.export_id || '—'} • SHA-256: ${(res?.output_sha256 || '').slice(0, 12)}… (${res?.size_bytes ?? 0} bytes)`
      );
    } catch (e) {
      setError(e?.message || `Export (${expFmt.toUpperCase()}) requires operator authorization.`);
    } finally {
      setExpBusy(false);
    }
  };

  const totalPages = Math.max(1, Math.ceil((data.total || 0) / 25));
  const estKb = Math.max(1, Math.round(((data.total || 0) * Math.max(1, visibleCols.length) * 18) / 1024));

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center gap-2 justify-between">
          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Select dataset"
              value={dataset}
              onChange={(e) => { setDataset(e.target.value); setPage(1); setSortBy(''); setFilterCol(''); setHiddenCols([]); }}
              className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white text-slate-800"
            >
              {DATASETS.map((ds) => <option key={ds} value={ds}>{ds}</option>)}
            </select>
            <input
              aria-label="Search rows"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1); }}
              placeholder="Global search..."
              className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white text-slate-800 w-44"
            />
            <span className="text-xs text-slate-500">{data.total || 0} rows • dups: {data.duplicate_count ?? 0}</span>
          </div>
          <button
            type="button"
            onClick={() => setExportOpen(true)}
            className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold shadow-sm"
          >
            Export / Convert…
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <select aria-label="Filter column" value={filterCol} onChange={(e) => { setFilterCol(e.target.value); setPage(1); }} className="border border-slate-300 rounded px-2 py-1 bg-white">
            <option value="">Column filter…</option>
            {allCols.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select aria-label="Filter operator" value={filterOp} onChange={(e) => { setFilterOp(e.target.value); setPage(1); }} className="border border-slate-300 rounded px-2 py-1 bg-white">
            {FILTER_OPS.map((op) => <option key={op} value={op}>{op}</option>)}
          </select>
          {filterOp !== 'is_null' && (
            <input aria-label="Filter value" value={filterVal} onChange={(e) => { setFilterVal(e.target.value); setPage(1); }} placeholder="Value..." className="border border-slate-300 rounded px-2 py-1 bg-white w-36" />
          )}
          <div className="flex flex-wrap gap-1 ml-auto">
            {EXPORT_FMTS.map((fmt) => {
              const ok = (formats?.export?.[fmt] || 'AVAILABLE') === 'AVAILABLE';
              return (
                <button
                  key={fmt}
                  type="button"
                  onClick={() => { setExpFmt(fmt); setExportOpen(true); }}
                  className={`px-2 py-0.5 rounded border text-[10px] font-mono ${ok ? 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100' : 'border-amber-200 bg-amber-50 text-amber-700'}`}
                >
                  {fmt.toUpperCase()}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {statusMsg && <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800">{statusMsg}</div>}
      {error && <div className="p-2.5 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase text-[10px]">
            <tr>
              {visibleCols.map((c) => (
                <th key={c} onClick={() => handleSort(c)} className="px-3 py-2 cursor-pointer select-none whitespace-nowrap hover:bg-slate-100">
                  {c}{sortBy === c ? (sortDesc ? ' ↓' : ' ↑') : ''}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data.rows || []).length === 0 ? (
              <tr><td colSpan={Math.max(1, visibleCols.length)} className="px-3 py-6 text-center text-slate-400">No rows match current filter.</td></tr>
            ) : (
              data.rows.map((r, i) => (
                <tr key={i} className="hover:bg-slate-50">
                  {visibleCols.map((c) => {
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
        <span>Page {page} of {totalPages} • Formula-safe, XSS-escaped, opaque export IDs</span>
        <div className="flex gap-2">
          <button type="button" disabled={page <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40">Prev</button>
          <button type="button" disabled={page >= totalPages} onClick={() => setPage((p) => Math.min(totalPages, p + 1))} className="px-2.5 py-1 rounded border border-slate-200 bg-white disabled:opacity-40">Next</button>
        </div>
      </div>

      {(data.column_stats || []).length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-semibold uppercase text-slate-600 mb-2">Column Statistics & Visibility</div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2 text-xs">
            {data.column_stats.slice(0, 12).map((s) => (
              <div key={s.column} className="p-2 rounded border border-slate-100 bg-slate-50 flex flex-col gap-0.5">
                <label className="flex items-center gap-1.5 font-mono font-semibold text-slate-800 truncate cursor-pointer">
                  <input type="checkbox" checked={!hiddenCols.includes(s.column)} onChange={() => toggleCol(s.column)} />
                  <span className="truncate">{s.column}</span>
                </label>
                <div className="text-[11px] text-slate-500">{s.inferred_type} • uniq {s.unique_count} • nulls {s.null_count}</div>
                {s.min !== undefined && <div className="text-[10px] font-mono text-slate-600">min {s.min} | avg {s.avg} | max {s.max}</div>}
              </div>
            ))}
          </div>
        </div>
      )}

      {exportOpen && createPortal(
        <div role="dialog" aria-label="Export dialog" className="fixed inset-0 z-[9999] bg-slate-900/40 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl border border-slate-200 shadow-xl w-full max-w-md p-5 space-y-4 text-xs">
            <div className="flex justify-between items-center">
              <h2 className="text-sm font-semibold text-slate-900">Export / Convert Dataset</h2>
              <button type="button" onClick={() => setExportOpen(false)} className="text-slate-400 hover:text-slate-700 font-bold">✕</button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <label className="space-y-1">
                <span className="text-slate-600">Format</span>
                <select value={expFmt} onChange={(e) => setExpFmt(e.target.value)} className="w-full border border-slate-300 rounded px-2 py-1.5 bg-white">
                  {EXPORT_FMTS.map((f) => <option key={f} value={f}>{f.toUpperCase()}</option>)}
                </select>
              </label>
              <label className="space-y-1">
                <span className="text-slate-600">Encoding</span>
                <select value={expEnc} onChange={(e) => setExpEnc(e.target.value)} className="w-full border border-slate-300 rounded px-2 py-1.5 bg-white">
                  <option value="utf-8">UTF-8</option>
                  <option value="utf-8-sig">UTF-8 BOM</option>
                </select>
              </label>
              {expFmt === 'csv' && (
                <label className="space-y-1 col-span-2">
                  <span className="text-slate-600">Delimiter</span>
                  <select value={expDelim} onChange={(e) => setExpDelim(e.target.value)} className="w-full border border-slate-300 rounded px-2 py-1.5 bg-white">
                    <option value=",">Comma (,)</option>
                    <option value=";">Semicolon (;)</option>
                    <option value="|">Pipe (|)</option>
                  </select>
                </label>
              )}
            </div>
            <div className="flex flex-wrap gap-4">
              <label className="flex items-center gap-1.5"><input type="checkbox" checked={expHeaders} onChange={(e) => setExpHeaders(e.target.checked)} /> Include headers</label>
              <label className="flex items-center gap-1.5"><input type="checkbox" checked={expRedact} onChange={(e) => setExpRedact(e.target.checked)} /> Redact secrets/emails</label>
            </div>
            {(expFmt === 'pdf' || expFmt === 'html') && (
              <div className="p-2 rounded bg-blue-50 border border-blue-200 text-blue-800 text-[11px]">
                REPORT_ONLY presentation format — NOT a lossless structured-data round trip.
              </div>
            )}
            <div className="text-[11px] text-slate-500">Dataset: <b>{dataset}</b> • Columns: <b>{visibleCols.length}</b> • Est. size: ~{estKb} KB • Requires local operator token.</div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setExportOpen(false)} className="px-3 py-1.5 rounded border border-slate-300 bg-white text-slate-700">Cancel</button>
              <button type="button" disabled={expBusy} onClick={runExport} className="px-3 py-1.5 rounded bg-blue-600 hover:bg-blue-700 text-white font-semibold disabled:opacity-50">
                {expBusy ? 'Exporting…' : 'Confirm Export'}
              </button>
            </div>
          </div>
        </div>,
        document.body
      )}
    </div>
  );
}
