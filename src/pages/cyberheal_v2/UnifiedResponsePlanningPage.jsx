import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UnifiedResponsePlanningPage({ refreshSignal }) {
  const [caps, setCaps] = useState([]);
  useEffect(() => { apiFetch('/api/v1/cyberheal-v2/capabilities').then((r) => setCaps(r?.items || [])).catch(() => {}); }, [refreshSignal]);
  return (
    <div className="space-y-4">
      <h1 className="text-lg font-semibold text-slate-900">Unified Response Planning</h1>
      <p className="text-xs text-slate-500">DAG-validated defensive capability registry • Host-mutating capabilities remain disabled</p>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-600 uppercase"><tr><th className="px-3 py-2">Capability</th><th className="px-3 py-2">Subsystem</th><th className="px-3 py-2">Mode</th><th className="px-3 py-2">Rollback</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {caps.map((c) => (
              <tr key={c.capability_id}><td className="px-3 py-2 font-mono">{c.capability_id}</td><td className="px-3 py-2">{c.subsystem}</td><td className="px-3 py-2 font-medium">{c.mode}</td><td className="px-3 py-2">{String(c.rollback_supported)}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
