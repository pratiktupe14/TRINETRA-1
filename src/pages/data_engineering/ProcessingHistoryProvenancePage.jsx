import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

export default function ProcessingHistoryProvenancePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/data-engineering/provenance');
      setData(r);
    } catch (e) {
      setError(e?.message || 'Failed to load provenance history.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const items = data?.items || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Processing History &amp; Provenance</h1>
          <p className="text-xs text-slate-500">End-to-end SHA-256 lineage from read-only source file to ZSTD Parquet artifact</p>
        </div>
        <span className="text-xs text-slate-500">Manifest: {data?.generated_at || '—'}</span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60">
              <th className="py-2 px-3">Adapter</th>
              <th className="py-2 px-3">Rows</th>
              <th className="py-2 px-3">Output Size</th>
              <th className="py-2 px-3">Rows/sec</th>
              <th className="py-2 px-3">DuckDB (C/W)</th>
              <th className="py-2 px-3">Source SHA</th>
              <th className="py-2 px-3">Parquet SHA</th>
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr><td colSpan={7} className="py-4 px-3 text-slate-500 text-center">No provenance entries recorded yet.</td></tr>
            ) : items.map((it) => (
              <tr key={it.job_id || it.output_path} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-medium text-slate-900">{it.source_dataset}</td>
                <td className="py-2 px-3 text-slate-700">{(it.row_count ?? 0).toLocaleString()}</td>
                <td className="py-2 px-3 text-slate-700">{formatBytes(it.output_bytes ?? 0)}</td>
                <td className="py-2 px-3 text-slate-700">{it.rows_per_sec ?? '—'}</td>
                <td className="py-2 px-3 text-slate-600">{it.duckdb_cold_ms ?? '—'} / {it.duckdb_warm_ms ?? '—'} ms</td>
                <td className="py-2 px-3 font-mono text-[10px] text-slate-500">{it.source_sha256 ? it.source_sha256.slice(0, 12) : '—'}</td>
                <td className="py-2 px-3 font-mono text-[10px] text-slate-500">{it.output_sha256 ? it.output_sha256.slice(0, 12) : '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
