import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EndpointIsolationCentrePage({ refreshSignal }) {
  const [proposals, setProposals] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/containment/proposals');
        setProposals(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load containment proposals');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading endpoint isolation centre…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Endpoint Isolation Centre</h1>
        <p className="text-xs text-slate-500">25-check Guardian-governed proposals • Physical-host isolation controls intentionally disabled</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Proposal ID</th>
              <th className="px-3 py-2">Endpoint</th>
              <th className="px-3 py-2">Category</th>
              <th className="px-3 py-2">Env</th>
              <th className="px-3 py-2">Scope</th>
              <th className="px-3 py-2">Approval</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {proposals.map((p) => (
              <tr key={p.proposal_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{p.proposal_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{p.managed_endpoint_id}</td>
                <td className="px-3 py-2 text-slate-700">{p.category}</td>
                <td className="px-3 py-2 text-slate-600">{p.execution_environment}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{p.containment_scope}</td>
                <td className="px-3 py-2 font-mono text-slate-500">{p.approval_ref || 'PENDING'}</td>
              </tr>
            ))}
            {proposals.length === 0 && (
              <tr><td colSpan={6} className="px-3 py-6 text-center text-slate-500">No containment proposals queued.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
