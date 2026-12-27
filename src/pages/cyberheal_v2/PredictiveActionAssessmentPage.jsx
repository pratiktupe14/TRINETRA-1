import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PredictiveActionAssessmentPage({ refreshSignal }) {
  const [scenarios, setScenarios] = useState([]);
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/scenarios').then((r) => setScenarios(r?.items || [])).catch(() => {}); }, [refreshSignal]);
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-slate-900">Predictive Action Assessment</h1>
      <p className="text-xs text-slate-500">14 integrated controlled scenarios (A–N) • Advisory World Model never overrides Guardian</p>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase"><tr><th className="px-3 py-2">ID</th><th className="px-3 py-2">Scenario</th><th className="px-3 py-2">Mode</th><th className="px-3 py-2">Expected</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {scenarios.map((s) => (
              <tr key={s.id}><td className="px-3 py-2 font-mono">{s.id}</td><td className="px-3 py-2">{s.title}</td><td className="px-3 py-2">{s.mode}</td><td className="px-3 py-2 font-mono">{s.expected}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
