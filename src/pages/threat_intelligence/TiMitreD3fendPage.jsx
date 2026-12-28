import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiMitreD3fendPage({ refreshSignal }) {
  const [search, setSearch] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}&limit=40` : '?limit=40';
      setData(await apiFetch(`/api/v3/threat-intelligence/d3fend${qs}`));
    } catch (e) { setError(e?.message || 'Failed to load D3FEND catalog.'); }
  }, [search]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">MITRE D3FEND Intelligence</h1>
          <p className="text-xs text-slate-500">{(data?.total ?? 0).toLocaleString()} ontology entities • Documented mapping != operational endpoint protection</p>
        </div>
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search defensive control..." className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs" />
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Entity ID</th><th className="py-2 px-3">Label</th><th className="py-2 px-3">Type</th><th className="py-2 px-3">Namespace</th></tr></thead>
          <tbody>
            {(data?.items || []).map((d) => (
              <tr key={d.entity_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono text-[11px]">{d.entity_id}</td>
                <td className="py-2 px-3 font-medium text-slate-900">{d.entity_label}</td>
                <td className="py-2 px-3 text-slate-600">{d.entity_type}</td>
                <td className="py-2 px-3 text-slate-500">{d.ontology_namespace}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
