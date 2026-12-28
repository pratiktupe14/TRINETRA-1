import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiSourcesFreshnessPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/threat-intelligence/sources')); }
    catch (e) { setError(e?.message || 'Failed to load intelligence sources.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Intelligence Sources &amp; Freshness</h1>
        <p className="text-xs text-slate-500">Registered local offline sources • Zero automatic internet downloads</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Source</th><th className="py-2 px-3">Scope</th><th className="py-2 px-3">Rows</th><th className="py-2 px-3">Freshness</th></tr></thead>
          <tbody>
            {(data?.sources || []).map((s) => (
              <tr key={s.source} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-medium text-slate-900">{s.source}</td>
                <td className="py-2 px-3"><span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${s.scope === 'FULL_DATASET' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-amber-50 text-amber-800 border-amber-200'}`}>{s.scope}</span></td>
                <td className="py-2 px-3 font-semibold">{(s.rows ?? 0).toLocaleString()}</td>
                <td className="py-2 px-3">{s.freshness}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
