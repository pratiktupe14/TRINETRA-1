import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiCompatibilityPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/network-intelligence/compatibility')); }
    catch (e) { setError(e?.message || 'Failed to load compatibility bridges.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const wm = data?.world_model || {};
  const det = data?.detection_engine || {};
  const ti = data?.threat_intelligence_kg || {};

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Cross-Subsystem Compatibility Matrix</h1>
        <p className="text-xs text-slate-500">Honest interface checks against World Model, Detection Engine (9.3.1), and TI/KG (9.2)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-3 text-xs">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="font-semibold text-slate-900">Legacy World Models</div>
          <span className="inline-block px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 font-mono text-[10px]">{wm.compatibility_status || '—'}</span>
          <p className="text-slate-600">{wm.reason}</p>
          <div className="font-mono text-[11px] text-slate-500">280d_altered={String(wm.legacy_280d_altered)} • training={String(wm.training_performed)}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="font-semibold text-slate-900">Detection Engine (9.3.1)</div>
          <span className="inline-block px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 font-mono text-[10px]">{det.integration_status || '—'}</span>
          <p className="text-slate-600">{det.note}</p>
          <div className="text-[11px] text-slate-500">Compatible: {(det.compatible_fields || []).join(', ')}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="font-semibold text-slate-900">Threat Intel / KG (9.2)</div>
          <span className="inline-block px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-mono text-[10px]">{ti.status || '—'}</span>
          <p className="text-slate-600">{ti.note}</p>
          <div className="text-[11px] text-slate-500">Mutated: {String(ti.knowledge_graph_mutated ?? false)}</div>
        </div>
      </div>
    </div>
  );
}
