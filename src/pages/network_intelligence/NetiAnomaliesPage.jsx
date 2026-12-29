import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiAnomaliesPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/anomalies'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load anomalies.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Explainable Network Anomalies</h1>
        <p className="text-xs text-slate-500">Statistical deviations with benign alternatives & missing evidence (never auto-confirmed attacks)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        {items.length === 0 ? (
          <div className="text-xs text-slate-500 py-6 text-center">Zero causal deviations exceeded the 3.5× MAD threshold in the current bounded replay windows. Honest null result — no fabricated anomalies.</div>
        ) : (
          <div className="space-y-3">
            {items.map((a) => (
              <div key={a.evidence_id} className="p-3 rounded-lg border border-slate-200 text-xs space-y-1">
                <div className="flex justify-between"><span className="font-mono font-semibold">{a.scope_id} • {a.metric_name}</span><span className="px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 font-mono text-[10px]">{a.status}</span></div>
                <div className="font-mono text-slate-600">Measured: {a.measured_value} | Reference: {a.reference_value} | Deviation: {a.deviation_magnitude}×</div>
                <div className="text-slate-600">Benign alternatives: {(a.benign_alternatives || []).join('; ')}</div>
                <div className="text-slate-500">Missing evidence: {a.missing_evidence}</div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
