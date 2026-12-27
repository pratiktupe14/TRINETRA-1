import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ContainmentHistoryAuditPage({ refreshSignal }) {
  const [lifecycle, setLifecycle] = useState([]);
  const [audit, setAudit] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [lRes, aRes] = await Promise.all([
          apiFetch('/api/v1/containment/lifecycle'),
          apiFetch('/api/v1/containment/audit'),
        ]);
        setLifecycle(lRes?.items || []);
        setAudit(aRes?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load containment history');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading containment history &amp; audit…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Containment History &amp; Audit</h1>
        <p className="text-xs text-slate-500">Lifecycle events ({lifecycle.length}) &amp; audit trail ({audit.length}) • Fixture vs simulated clearly separated</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Event ID</th>
              <th className="px-3 py-2">Endpoint</th>
              <th className="px-3 py-2">State</th>
              <th className="px-3 py-2">Env</th>
              <th className="px-3 py-2">Verification</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {lifecycle.map((ev) => (
              <tr key={ev.event_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{ev.event_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{ev.managed_endpoint_id}</td>
                <td className="px-3 py-2 font-medium text-slate-700">{ev.state}</td>
                <td className="px-3 py-2 text-slate-600">{ev.execution_environment}</td>
                <td className="px-3 py-2 text-slate-600">{ev.verification_status}</td>
              </tr>
            ))}
            {lifecycle.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No containment lifecycle events recorded yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
