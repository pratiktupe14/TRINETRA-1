import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ServiceHealthPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch(`/api/v1/endpoint/services?limit=150&search=${encodeURIComponent(search)}`);
        setItems(res.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load services');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal, search]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Service Health</h1>
          <p className="text-xs text-slate-500">Read-only Windows service status (service restart controls deferred to Phase 7.5).</p>
        </div>
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search service…"
          className="px-3 py-1.5 text-xs bg-white border border-slate-200 rounded-lg"
        />
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr>
              <th className="px-3 py-2">Service Name</th>
              <th className="px-3 py-2">Display Name</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">Start Type</th>
              <th className="px-3 py-2">PID</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">Loading services…</td></tr>
            ) : items.length === 0 ? (
              <tr><td colSpan={5} className="px-4 py-6 text-center text-slate-500">No services reported.</td></tr>
            ) : items.map((s) => (
              <tr key={s.service_name} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono text-slate-900">{s.service_name}</td>
                <td className="px-3 py-2 text-slate-700">{s.display_name || '—'}</td>
                <td className="px-3 py-2">
                  <span className={`px-2 py-0.5 rounded border ${s.status === 'RUNNING' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' : 'bg-slate-100 text-slate-600 border-slate-200'}`}>
                    {s.status}
                  </span>
                </td>
                <td className="px-3 py-2 text-slate-600">{s.start_type}</td>
                <td className="px-3 py-2 font-mono text-slate-500">{s.pid ?? '—'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
