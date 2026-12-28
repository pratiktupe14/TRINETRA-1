import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiMitreAttackPage({ refreshSignal }) {
  const [domain, setDomain] = useState('ENTERPRISE');
  const [search, setSearch] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const p = new URLSearchParams({ domain, limit: '40' });
      if (search.trim()) p.set('search', search.trim());
      setData(await apiFetch(`/api/v3/threat-intelligence/attack?${p.toString()}`));
    } catch (e) { setError(e?.message || 'Failed to load ATT&CK entities.'); }
  }, [domain, search]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">MITRE ATT&amp;CK Intelligence</h1>
          <p className="text-xs text-slate-500">Domain: {domain} • {(data?.total ?? 0).toLocaleString()} entities • Defensive classification only</p>
        </div>
        <div className="flex gap-2">
          <select value={domain} onChange={(e) => setDomain(e.target.value)} className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs">
            <option value="ENTERPRISE">Enterprise</option>
            <option value="ICS">ICS</option>
            <option value="MOBILE">Mobile</option>
          </select>
          <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search ID or name..." className="px-2.5 py-1.5 rounded-lg border border-slate-300 bg-white text-xs" />
        </div>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">External ID</th><th className="py-2 px-3">Name</th><th className="py-2 px-3">Type</th><th className="py-2 px-3">Version</th><th className="py-2 px-3">Status</th></tr></thead>
          <tbody>
            {(data?.items || []).map((o) => (
              <tr key={`${o.attack_domain}-${o.stix_id}`} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 font-mono font-semibold whitespace-nowrap">{o.external_id || '—'}</td>
                <td className="py-2 px-3 font-medium text-slate-900">{o.name}</td>
                <td className="py-2 px-3 text-slate-600">{o.entity_type}</td>
                <td className="py-2 px-3 text-slate-500">{o.source_version}</td>
                <td className="py-2 px-3">{o.revoked ? 'REVOKED' : o.deprecated ? 'DEPRECATED' : 'ACTIVE'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
