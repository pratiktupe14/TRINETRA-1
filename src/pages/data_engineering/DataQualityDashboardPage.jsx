import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DataQualityDashboardPage({ refreshSignal }) {
  const [reports, setReports] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/data-engineering/quality?limit=20');
      setReports(r?.items || []);
    } catch (e) {
      setError(e?.message || 'Failed to load quality dashboard.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Data Quality Dashboard</h1>
        <p className="text-xs text-slate-500">Polars lazy Parquet audits • Missing values, duplicates &amp; completeness ratios</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Artifact</th><th className="py-2 px-3">Rows</th><th className="py-2 px-3">Cols</th><th className="py-2 px-3">Total Nulls</th><th className="py-2 px-3">Duplicates</th><th className="py-2 px-3">Completeness</th></tr></thead>
          <tbody>
            {reports.length === 0 ? (
              <tr><td colSpan={6} className="py-4 px-3 text-slate-500 text-center">No Parquet artifacts scanned yet.</td></tr>
            ) : reports.map((r) => (
              <tr key={r.relative_path} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px] text-slate-900">{r.relative_path}</td>
                <td className="py-2 px-3 text-slate-700">{r.row_count ?? '—'}</td>
                <td className="py-2 px-3 text-slate-700">{r.column_count ?? '—'}</td>
                <td className="py-2 px-3 text-slate-700">{r.total_nulls ?? '—'}</td>
                <td className="py-2 px-3 text-slate-700">{r.duplicate_rows ?? '—'}</td>
                <td className="py-2 px-3">
                  {r.error ? (
                    <span className="text-red-600">{r.error}</span>
                  ) : (
                    <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${r.completeness_ratio >= 0.99 ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-amber-50 text-amber-800 border-amber-200'}`}>
                      {((r.completeness_ratio ?? 0) * 100).toFixed(2)}%
                    </span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
