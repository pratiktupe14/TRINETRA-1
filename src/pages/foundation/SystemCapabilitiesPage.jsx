import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

function capTone(st) {
  if (['OPERATIONAL_READ_ONLY', 'OPERATIONAL_FIXTURE', 'AVAILABLE'].includes(st)) return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (['SIMULATION_ONLY', 'RESEARCH_ONLY'].includes(st)) return 'bg-amber-50 text-amber-800 border-amber-200';
  if (['HOST_DISABLED', 'DESIGN_ONLY_DISABLED', 'RESOURCE_BLOCKED'].includes(st)) return 'bg-red-50 text-red-700 border-red-200';
  return 'bg-slate-100 text-slate-600 border-slate-200';
}

export default function SystemCapabilitiesPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [filter, setFilter] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const qs = filter ? `?availability=${encodeURIComponent(filter)}` : '';
      const res = await apiFetch(`/api/v3/foundation/capabilities${qs}`);
      setItems(res?.items || []);
    } catch (err) {
      setError(err?.message || 'Failed to load capabilities.');
    }
  }, [filter]);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">System Capabilities</h1>
          <p className="text-xs text-slate-500">Honest runtime availability ({items.length} capabilities) • No unsafe enable controls exposed</p>
        </div>
        <select value={filter} onChange={(e) => setFilter(e.target.value)} className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs">
          <option value="">All Statuses</option>
          <option value="OPERATIONAL_READ_ONLY">OPERATIONAL_READ_ONLY</option>
          <option value="OPERATIONAL_FIXTURE">OPERATIONAL_FIXTURE</option>
          <option value="SIMULATION_ONLY">SIMULATION_ONLY</option>
          <option value="RESEARCH_ONLY">RESEARCH_ONLY</option>
          <option value="PLANNED">PLANNED</option>
          <option value="HOST_DISABLED">HOST_DISABLED</option>
          <option value="RESOURCE_BLOCKED">RESOURCE_BLOCKED</option>
        </select>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60">
              <th className="py-2.5 px-3">Capability</th>
              <th className="py-2.5 px-3">Availability</th>
              <th className="py-2.5 px-3">Phase</th>
              <th className="py-2.5 px-3">Safety Restrictions</th>
            </tr>
          </thead>
          <tbody>
            {items.map((c) => (
              <tr key={c.capability_id} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3">
                  <div className="font-medium text-slate-900">{c.name}</div>
                  <div className="text-[11px] text-slate-500">{c.description}</div>
                </td>
                <td className="py-2 px-3">
                  <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${capTone(c.availability)}`}>{c.availability}</span>
                </td>
                <td className="py-2 px-3 text-slate-600">{c.planned_phase}</td>
                <td className="py-2 px-3 text-slate-600">{c.safety_restrictions}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
