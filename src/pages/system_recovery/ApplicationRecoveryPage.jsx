import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ApplicationRecoveryPage({ refreshSignal }) {
  const [apps, setApps] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/system-recovery/applications');
        setApps(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load application inventory');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading authorized applications…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Application Recovery</h1>
        <p className="text-xs text-slate-500">Explicitly authorized applications &amp; TRINETRA-owned disposable test fixtures only</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">App ID</th>
              <th className="px-3 py-2">Name</th>
              <th className="px-3 py-2">Owned Fixture</th>
              <th className="px-3 py-2">Expected</th>
              <th className="px-3 py-2">Observed</th>
              <th className="px-3 py-2">Recovery Auth</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {apps.map((a) => (
              <tr key={a.app_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{a.app_id}</td>
                <td className="px-3 py-2 font-medium text-slate-900">{a.app_name}</td>
                <td className="px-3 py-2">{String(a.is_owned_fixture)}</td>
                <td className="px-3 py-2 text-slate-600">{a.expected_state}</td>
                <td className="px-3 py-2 text-slate-700">{a.last_health_state}</td>
                <td className="px-3 py-2">{String(a.authorized_for_recovery)}</td>
              </tr>
            ))}
            {apps.length === 0 && (
              <tr><td colSpan={6} className="px-3 py-6 text-center text-slate-500">No authorized application fixtures registered yet. Ordinary user applications are never auto-registered.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
