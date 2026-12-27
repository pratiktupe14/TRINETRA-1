import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function RepositoryManagementPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/code-security/repositories');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load repositories');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading authorized repositories…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Repository Management</h1>
        <p className="text-xs text-slate-500">Explicitly authorized local repositories only • Root drives &amp; unapproved paths blocked</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Repo ID</th>
              <th className="px-3 py-2">Name</th>
              <th className="px-3 py-2">Type</th>
              <th className="px-3 py-2">Branch</th>
              <th className="px-3 py-2">Commit</th>
              <th className="px-3 py-2">Scan Auth</th>
              <th className="px-3 py-2">Repair Auth</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((r) => (
              <tr key={r.repo_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{r.repo_id}</td>
                <td className="px-3 py-2 font-medium text-slate-900">{r.display_name}</td>
                <td className="px-3 py-2 text-slate-600">{r.repo_type}</td>
                <td className="px-3 py-2 text-slate-600">{r.branch}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{r.commit_sha}</td>
                <td className="px-3 py-2">{String(r.scan_authorized)}</td>
                <td className="px-3 py-2">{String(r.repair_authorized)}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={7} className="px-3 py-6 text-center text-slate-500">No authorized repositories registered yet. Register via operator-authenticated API.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
