import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ProcessMonitoringPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch(`/api/v1/endpoint/processes?limit=150&search=${encodeURIComponent(search)}`);
        setItems(res.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load processes');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal, search]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Process Monitoring</h1>
          <p className="text-xs text-slate-500">Read-only metadata (zero command-line secrets, zero kill/suspend actions).</p>
        </div>
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search name or PID…"
          className="px-3 py-1.5 text-xs bg-white border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500"
        />
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 overflow-x-auto shadow-sm">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
            <tr>
              <th className="px-3 py-2">PID</th>
              <th className="px-3 py-2">PPID</th>
              <th className="px-3 py-2">Process</th>
              <th className="px-3 py-2">Status</th>
              <th className="px-3 py-2">CPU %</th>
              <th className="px-3 py-2">RSS (MB)</th>
              <th className="px-3 py-2">Threads</th>
              <th className="px-3 py-2">Conns</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {loading ? (
              <tr><td colSpan={8} className="px-4 py-6 text-center text-slate-500">Loading processes…</td></tr>
            ) : items.length === 0 ? (
              <tr><td colSpan={8} className="px-4 py-6 text-center text-slate-500">No matching processes.</td></tr>
            ) : items.map((p) => (
              <tr key={p.pid} className="hover:bg-slate-50">
                <td className="px-3 py-2 font-mono">{p.pid}</td>
                <td className="px-3 py-2 font-mono text-slate-500">{p.ppid ?? '—'}</td>
                <td className="px-3 py-2 font-medium text-slate-800">{p.name}</td>
                <td className="px-3 py-2 text-slate-600">{p.status}</td>
                <td className="px-3 py-2">{p.cpu_pct ?? '—'}</td>
                <td className="px-3 py-2">{p.memory_mb ?? '—'}</td>
                <td className="px-3 py-2">{p.num_threads ?? '—'}</td>
                <td className="px-3 py-2">{p.connection_count ?? 0}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
