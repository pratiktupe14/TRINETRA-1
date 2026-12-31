import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function FirewallRulesPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        setError('');
        const res = await apiFetch(`/api/v1/firewall/rules?limit=100&search=${encodeURIComponent(search)}`);
        if (active) setItems(res.items || []);
      } catch (e) {
        if (active && e?.name !== 'AbortError') setError(e?.message || 'Failed to load firewall rules');
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => { active = false; };
  }, [refreshSignal, search]);

  return (
    <div className="space-y-4">
      {error && <div className="p-3 rounded-xl border border-red-200 bg-red-50 text-xs text-red-700">{error}</div>}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Firewall Rule Management</h1>
          <p className="text-xs text-slate-500">Read-only Windows Firewall inventory (cached; existing host rules cannot be edited or deleted).</p>
        </div>
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search rule…" className="px-3 py-1.5 text-xs bg-white border border-slate-200 rounded-lg" />
      </div>
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr><th className="px-3 py-2">Display Name</th><th className="px-3 py-2">Dir</th><th className="px-3 py-2">Action</th><th className="px-3 py-2">Enabled</th><th className="px-3 py-2">Ownership</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">Loading rules…</td></tr> : items.length === 0 ? <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">No rules returned.</td></tr> : items.map((r) => (
              <tr key={r.rule_id} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-medium text-slate-800">{r.display_name}</td>
                <td className="px-3 py-2">{r.direction}</td>
                <td className="px-3 py-2">{r.action}</td>
                <td className="px-3 py-2">{String(r.enabled)}</td>
                <td className="px-3 py-2 text-slate-500">{r.ownership}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
