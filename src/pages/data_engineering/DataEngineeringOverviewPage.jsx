import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

function badge(s) {
  const v = String(s || '').toUpperCase();
  if (['OK', 'COMPLETED', 'ALLOWED', 'SAMPLE_PARQUET_READY'].includes(v)) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (['EMPTY', 'UNCONFIGURED', 'RESOURCE_BLOCKED', 'STREAMING', 'BOUNDED_SAMPLE_ONLY'].includes(v)) return 'bg-amber-50 text-amber-800 border-amber-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function DataEngineeringOverviewPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [stats, setStats] = useState(null);
  const [worker, setWorker] = useState(null);
  const [sem, setSem] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [o, s, w, sm] = await Promise.all([
        apiFetch('/api/v3/data-engineering/overview'),
        apiFetch('/api/v3/data-engineering/statistics'),
        apiFetch('/api/v3/data-engineering/worker/status'),
        apiFetch('/api/v3/data-engineering/semantic/overview'),
      ]);
      setOv(o);
      setStats(s);
      setWorker(w);
      setSem(sm);
    } catch (e) {
      setError(e?.message || 'Failed to load data engineering overview.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const domains = Object.entries(stats?.adapters_by_domain || {});
  const adm = worker?.resource_admission;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Data Engineering Overview</h1>
          <p className="text-xs text-slate-500">Phase 9.0E • PyArrow ZSTD Parquet • Polars lazy • Bounded DuckDB • Governed Single Worker</p>
        </div>
        <div className="flex gap-2">
          <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${badge(adm?.status)}`}>{adm?.status || 'CHECKING'}</span>
          <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${badge(ov?.manifest_status)}`}>{ov?.manifest_status || 'LOADING'}</span>
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {adm?.reasons?.length > 0 && (
        <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-900">
          <span className="font-semibold">Resource Guard:</span> {adm.reasons.join(' • ')}
        </div>
      )}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Dataset Adapters</div>
          <div className="text-2xl font-semibold mt-1">{ov?.adapters_count ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">Across {domains.length} domains</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Semantic Datasets (v3.1)</div>
          <div className="text-2xl font-semibold mt-1">{sem?.datasets_processed ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">Advisory knowledge tables</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Parquet Artifacts</div>
          <div className="text-2xl font-semibold mt-1">{ov?.parquet_artifacts_count ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">{formatBytes(ov?.parquet_total_bytes ?? 0)} ({stats?.compression || 'zstd'})</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Worker Queue</div>
          <div className="text-2xl font-semibold mt-1">{worker?.queue_length ?? 0}</div>
          <div className="text-xs text-slate-500 mt-1">Blocked: {worker?.resource_blocked_count ?? 0} • Active: {worker?.active_job ? '1' : '0'}</div>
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
          <div className="text-xs text-slate-500 mt-1">Null checks, duplicate audits &amp; edge filtering</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Analytical Engine</div>
          <div className="text-sm font-semibold mt-1">DuckDB ({ov?.stack?.analytics || 'duckdb'})</div>
          <div className="text-xs text-slate-500 mt-1">256 MB / 2 threads; zero arbitrary SQL</div>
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
