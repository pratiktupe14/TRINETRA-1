import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

function badge(s) {
  const v = String(s || '').toUpperCase();
  if (['OK', 'COMPLETED', 'SAMPLE_PARQUET_READY'].includes(v)) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (['EMPTY', 'UNCONFIGURED', 'STREAMING', 'BOUNDED_SAMPLE_ONLY'].includes(v)) return 'bg-amber-50 text-amber-800 border-amber-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function DataEngineeringOverviewPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [stats, setStats] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [o, s] = await Promise.all([
        apiFetch('/api/v3/data-engineering/overview'),
        apiFetch('/api/v3/data-engineering/statistics'),
      ]);
      setOv(o);
      setStats(s);
    } catch (e) {
      setError(e?.message || 'Failed to load data engineering overview.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const domains = Object.entries(stats?.adapters_by_domain || {});

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Data Engineering Overview</h1>
          <p className="text-xs text-slate-500">Apache Parquet (ZSTD) • PyArrow streaming • Polars lazy transforms • Bounded DuckDB analytics</p>
        </div>
        <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${badge(ov?.manifest_status)}`}>{ov?.manifest_status || 'LOADING'}</span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Dataset Adapters</div>
          <div className="text-2xl font-semibold mt-1">{ov?.adapters_count ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">Across {domains.length} security domains</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Registered Schemas</div>
          <div className="text-2xl font-semibold mt-1">{ov?.schemas_count ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">2 legacy isolated • 5 v3 Parquet</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Parquet Artifacts</div>
          <div className="text-2xl font-semibold mt-1">{ov?.parquet_artifacts_count ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">{formatBytes(ov?.parquet_total_bytes ?? 0)} ({stats?.compression || 'zstd'})</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Processed Sample Rows</div>
          <div className="text-2xl font-semibold mt-1">{(stats?.processed_total_rows ?? 0).toLocaleString()}</div>
          <div className="text-xs text-slate-500 mt-1">Raw datasets remain read-only</div>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Parquet Writer</div>
          <div className="text-sm font-semibold mt-1">PyArrow ({ov?.stack?.parquet || 'pyarrow'})</div>
          <div className="text-xs text-slate-500 mt-1">Atomic temp-to-final ZSTD row-group commits</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Lazy Transforms</div>
          <div className="text-sm font-semibold mt-1">Polars ({ov?.stack?.lazy_transforms || 'polars'})</div>
          <div className="text-xs text-slate-500 mt-1">Null checks, duplicate audits &amp; group summaries</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Analytical Engine</div>
          <div className="text-sm font-semibold mt-1">DuckDB ({ov?.stack?.analytics || 'duckdb'})</div>
          <div className="text-xs text-slate-500 mt-1">Memory &amp; thread capped; zero arbitrary SQL</div>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Domain</th><th className="py-2 px-3">Adapters</th></tr></thead>
          <tbody>
            {domains.map(([d, c]) => (
              <tr key={d} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-medium text-slate-900">{d}</td>
                <td className="py-2 px-3 text-slate-700">{c}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
