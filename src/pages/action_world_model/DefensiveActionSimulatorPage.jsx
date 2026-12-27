import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DefensiveActionSimulatorPage({ refreshSignal }) {
  const [scenarios, setScenarios] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/action-world-model/scenarios');
        setScenarios(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load scenarios');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading Defensive Action Simulator…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Defensive Action Simulator</h1>
        <p className="text-xs text-slate-500">Paired intervention vs NO_ACTION control scenarios • No Execute-on-Host button</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase"><tr><th className="px-3 py-2">Scenario ID</th><th className="px-3 py-2">Control</th><th className="px-3 py-2">Intervention</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {scenarios.map((s) => (
              <tr key={s.scenario_id}><td className="px-3 py-2 font-mono text-slate-900">{s.scenario_id}</td><td className="px-3 py-2 text-slate-600">{s.control}</td><td className="px-3 py-2 font-medium text-slate-800">{s.intervention}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
