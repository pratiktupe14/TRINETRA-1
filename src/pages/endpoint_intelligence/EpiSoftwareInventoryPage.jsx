import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiSoftwareInventoryPage({ refreshSignal }) {
  const [data, setData] = useState({ items: [], total: 0 });
  const [search, setSearch] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const q = new URLSearchParams({ limit: '60' });
      if (search.trim()) q.set('search', search.trim());
      setData(await apiFetch(`/api/v3/endpoint-intelligence/software?${q.toString()}`));
    } catch (e) { setError(e?.message || 'Failed to load software inventory.'); }
  }, [search]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Software &amp; Update Intelligence</h1><p className="text-xs text-slate-500">Read-only authorized package inventory ({data.total} packages) • Zero auto-installs or updates</p></div>
      <div className="bg-white p-3 rounded-xl border border-slate-200 shadow-sm"><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Filter package name..." className="w-full max-w-sm border border-slate-300 rounded-lg px-3 py-1.5 text-xs" /></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200"><tr><th className="p-3">Package</th><th className="p-3">Version</th><th className="p-3">Ecosystem</th><th className="p-3">Provenance</th><th className="p-3">Observed</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {data.items.map((p) => <tr key={`${p.ecosystem}:${p.name}`}><td className="p-3 font-medium">{p.name}</td><td className="p-3 font-mono">{p.version}</td><td className="p-3">{p.ecosystem}</td><td className="p-3 text-slate-500">{p.source_provenance}</td><td className="p-3 font-mono text-[10px]">{p.observed_at}</td></tr>)}
          </tbody>
        </table>
      </div>
    </div>
  );
}
