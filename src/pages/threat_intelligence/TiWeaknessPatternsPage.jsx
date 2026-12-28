import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiWeaknessPatternsPage({ refreshSignal }) {
  const [search, setSearch] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}&limit=40` : '?limit=40';
      setData(await apiFetch(`/api/v3/threat-intelligence/capec${qs}`));
    } catch (e) { setError(e?.message || 'Failed to load CAPEC patterns.'); }
  }, [search]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Weakness &amp; Pattern Relationships</h1>
          <p className="text-xs text-slate-500">MITRE CAPEC ({(data?.total ?? 0).toLocaleString()} patterns) with source-declared CWE links • Defensive review only</p>
        </div>
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search CAPEC ID or name..." className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs" />
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">CAPEC ID</th><th className="py-2 px-3">Name</th><th className="py-2 px-3">Abstraction</th><th className="py-2 px-3">Related CWEs</th></tr></thead>
          <tbody>
            {(data?.items || []).map((p) => (
              <tr key={p.capec_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono font-semibold whitespace-nowrap">{p.capec_id}</td>
                <td className="py-2 px-3 font-medium text-slate-900">{p.name}</td>
                <td className="py-2 px-3 text-slate-600">{p.abstraction || '—'}</td>
                <td className="py-2 px-3 font-mono text-[10px] text-slate-600">{p.related_cwes || 'None'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
