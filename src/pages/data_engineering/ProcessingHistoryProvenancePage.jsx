import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

export default function ProcessingHistoryProvenancePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [recon, setRecon] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [r, b] = await Promise.all([
        apiFetch('/api/v3/data-engineering/provenance'),
        apiFetch('/api/v3/data-engineering/benchmarks/reconciliation'),
      ]);
      setData(r);
      setRecon(b);
    } catch (e) {
      setError(e?.message || 'Failed to load provenance history.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const items = data?.items || [];
  const p90e = recon?.phase9_0e_benchmarks || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Processing History &amp; Provenance</h1>
          <p className="text-xs text-slate-500">End-to-end SHA-256 lineage &amp; equivalent-scope Phase 9.0E benchmarks</p>
        </div>
        <span className="text-xs text-slate-500">Manifest: {data?.generated_at || '—'}</span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Phase 9.0E Equivalent-Scope Benchmarks ({p90e.length})</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Dataset</th><th className="py-2 px-3">Scope</th><th className="py-2 px-3">Consumed</th><th className="py-2 px-3">Output</th><th className="py-2 px-3">Eq-Scope Ratio</th><th className="py-2 px-3">Rows/s</th><th className="py-2 px-3">DuckDB (C/W)</th></tr></thead>
          <tbody>
            {p90e.map((b) => (
              <tr key={b.dataset_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px]">{b.dataset_id}</td>
                <td className="py-2 px-3">{b.processing_scope}</td>
                <td className="py-2 px-3">{formatBytes(b.source_bytes_consumed)}</td>
                <td className="py-2 px-3">{formatBytes(b.output_parquet_bytes)}</td>
                <td className="py-2 px-3 font-semibold">{b.equivalent_scope_compression_ratio ?? '—'}×</td>
                <td className="py-2 px-3">{b.rows_per_sec}</td>
                <td className="py-2 px-3">{b.duckdb_cold_ms ?? '—'} / {b.duckdb_warm_ms ?? '—'} ms</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-3 py-2 border-b border-slate-200 text-xs font-semibold text-slate-700">Phase 9.0D Historical Sample Lineage ({items.length})</div>
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Adapter</th><th className="py-2 px-3">Rows</th><th className="py-2 px-3">Output Size</th><th className="py-2 px-3">Rows/sec</th><th className="py-2 px-3">DuckDB (C/W)</th><th className="py-2 px-3">Source SHA</th><th className="py-2 px-3">Parquet SHA</th></tr></thead>
          <tbody>
            {items.map((it) => (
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
