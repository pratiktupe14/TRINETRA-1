import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ActionExperienceExplorerPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/action-world-model/experiences?limit=100');
        setItems(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load action experiences');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading action-outcome experience explorer…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Action Experience &amp; Learning Explorer</h1>
        <p className="text-xs text-slate-500">Verified episode provenance ({items.length} shown) • Simulated vs actual vs unsupported strictly labeled</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase"><tr><th className="px-3 py-2">Episode</th><th className="px-3 py-2">Scenario</th><th className="px-3 py-2">Action</th><th className="px-3 py-2">Evidence</th><th className="px-3 py-2">Verified</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((x) => (
              <tr key={x.experience_id}>
                <td className="px-3 py-2 font-mono text-slate-900">{x.episode_id}</td>
                <td className="px-3 py-2 font-mono text-slate-600">{x.scenario_id}</td>
                <td className="px-3 py-2 text-slate-800">{x.action}</td>
                <td className="px-3 py-2 text-slate-600">{x.evidence_class}</td>
                <td className="px-3 py-2">{String(x.verified_success)}</td>
              </tr>
            ))}
            {items.length === 0 && (
              <tr><td colSpan={5} className="px-3 py-6 text-center text-slate-500">No action-outcome experiences stored yet.</td></tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
