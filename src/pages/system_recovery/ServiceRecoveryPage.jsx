import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ServiceRecoveryPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/system-recovery/service-findings');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load service failure findings');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading service diagnostics…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Service Recovery</h1>
        <p className="text-xs text-slate-500">Read-only Windows service failure intelligence • Security services protected • Host service mutation disabled</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2">Finding ID</th>
              <th className="px-3 py-2">Service</th>
              <th className="px-3 py-2">Classification</th>
              <th className="px-3 py-2">Host Mutation</th>
              <th className="px-3 py-2">Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((f) => (
              <tr key={f.finding_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{f.finding_id}</td>
                <td className="px-3 py-2 font-medium text-slate-900">{f.service_name}</td>
                <td className="px-3 py-2 text-slate-700">{f.classification}</td>
                <td className="px-3 py-2 text-slate-600">{String(f.host_mutation_allowed)}</td>
                <td className="px-3 py-2 text-slate-500">{f.note}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No stopped automatic-startup service findings recorded.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
