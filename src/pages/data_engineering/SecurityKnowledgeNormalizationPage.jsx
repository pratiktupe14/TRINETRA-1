import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

export default function SecurityKnowledgeNormalizationPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/data-engineering/semantic/overview');
      setData(r);
    } catch (e) {
      setError(e?.message || 'Failed to load security knowledge normalization.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const items = data?.items || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Security Knowledge Normalization</h1>
          <p className="text-xs text-slate-500">Relation-preserving Parquet tables (schema v{data?.schema_version || '3.1.0'}) • Advisory intelligence only</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-xs font-semibold text-emerald-700">
          {data?.datasets_processed ?? 0} datasets normalized
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        {items.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-4 text-xs text-slate-500">No semantic knowledge manifest found yet.</div>
        ) : items.map((it) => (
          <div key={it.dataset_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="font-mono text-xs font-semibold text-slate-900">{it.dataset_id}</div>
              <div className="flex gap-1.5">
                <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${it.scope === 'FULL_DATASET' ? 'bg-blue-50 text-blue-700 border-blue-200' : 'bg-amber-50 text-amber-800 border-amber-200'}`}>{it.scope}</span>
                <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${it.validation_passed ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-red-50 text-red-700 border-red-200'}`}>{it.validation_passed ? 'VERIFIED' : 'WARN/FAIL'}</span>
              </div>
            </div>
            <div className="space-y-1">
              {(it.outputs || []).map((o) => (
                <div key={o.relative_path} className="flex items-center justify-between text-[11px] bg-slate-50 border border-slate-100 rounded px-2 py-1">
                  <span className="font-mono text-slate-700 truncate max-w-[65%]">{o.relative_path}</span>
                  <span className="text-slate-600">{(o.rows ?? 0).toLocaleString()} rows • {formatBytes(o.size_bytes ?? 0)}</span>
                </div>
              ))}
            </div>
            {it.benchmark && (
              <div className="text-[11px] text-slate-500">
                Eq-scope ratio: <span className="font-semibold text-slate-700">{it.benchmark.equivalent_scope_compression_ratio ?? '—'}×</span> • {it.benchmark.rows_per_sec} rows/s • DuckDB C/W: {it.benchmark.duckdb_cold_ms ?? '—'} / {it.benchmark.duckdb_warm_ms ?? '—'} ms
              </div>
            )}
            {it.warnings?.length > 0 && (
              <div className="text-[11px] text-amber-700">Warnings: {it.warnings.join(', ')}</div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
