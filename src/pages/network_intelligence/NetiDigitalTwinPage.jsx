import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiDigitalTwinPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/digital-twin'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load digital twin snapshots.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Network Digital Twin State</h1>
        <p className="text-xs text-slate-500">Strict separation of observed, estimated, simulated & missing values • Legacy 280-D / 31-D / 65-D unaltered</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        {items.map((t) => {
          const p = t.payload || {};
          return (
            <div key={t.snapshot_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
              <div className="flex justify-between items-center"><span className="font-mono font-semibold text-slate-900">{t.snapshot_id}</span><span className="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 font-mono text-[10px]">{t.state_origin}</span></div>
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">Observed</div><div className="font-mono text-[11px] mt-1">Devices: {p.observed_values?.device_count ?? 0} | Edges: {p.observed_values?.topology_edge_count ?? 0} | Flows: {p.observed_values?.total_flows ?? 0}</div></div>
                <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">Estimated</div><div className="font-mono text-[11px] mt-1">Avg flows/win: {p.estimated_values?.avg_flows_per_window ?? 0} | Density: {p.estimated_values?.graph_density ?? 0}</div></div>
              </div>
              <div className="text-[11px] text-slate-500">Missing mask: {(p.missing_feature_mask || []).join(', ')}</div>
              <div className="text-[11px] font-mono text-emerald-700">legacy_280d_altered={String(p.legacy_280d_altered ?? false)} • training_performed={String(p.training_performed ?? false)}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
