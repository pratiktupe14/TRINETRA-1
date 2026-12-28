import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch, formatBytes } from '../../utils/api';

export default function ParquetStorageExplorerPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/data-engineering/artifacts');
      setData(r);
    } catch (e) {
      setError(e?.message || 'Failed to load Parquet explorer.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const items = data?.items || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Parquet Storage Explorer</h1>
          <p className="text-xs text-slate-500">Approved ZSTD-compressed artifacts inside 12_processed/parquet • Excluded from Git</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-slate-200 bg-slate-50 text-xs font-semibold text-slate-700">
          {data?.total_count ?? 0} files • {formatBytes(data?.total_bytes ?? 0)}
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Relative Path</th><th className="py-2 px-3">Size</th><th className="py-2 px-3">Modified (UTC)</th></tr></thead>
          <tbody>
            {items.length === 0 ? (
              <tr><td colSpan={3} className="py-4 px-3 text-slate-500 text-center">No Parquet files found in processed root.</td></tr>
            ) : items.map((a) => (
              <tr key={a.relative_path} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px] text-slate-900">{a.relative_path}</td>
                <td className="py-2 px-3 text-slate-700">{formatBytes(a.size_bytes)}</td>
                <td className="py-2 px-3 text-slate-500">{a.modified_utc}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
