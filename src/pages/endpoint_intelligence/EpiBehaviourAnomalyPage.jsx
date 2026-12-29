import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiBehaviourAnomalyPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setItems((await apiFetch('/api/v3/endpoint-intelligence/anomalies'))?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load anomaly observations.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Behaviour &amp; Anomaly Intelligence</h1><p className="text-xs text-slate-500">Causal rolling median / MAD / EWMA baselines • Statistical deviations are NOT attack probabilities</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200"><tr><th className="p-3">Metric</th><th className="p-3">Category</th><th className="p-3">Observed / Baseline</th><th className="p-3">Mod-Z</th><th className="p-3">Recommendation</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((a) => (
              <tr key={a.observation_id}><td className="p-3 font-mono">{a.metric_category}</td><td className="p-3"><span className="px-2 py-0.5 rounded-full bg-slate-100 text-[10px] font-mono">{a.category}</span></td><td className="p-3">{a.observed_value ?? '-'} / {a.baseline_value ?? '-'}</td><td className="p-3 font-mono">{a.deviation_magnitude ?? '-'}</td><td className="p-3 text-slate-600">{a.review_recommendation}</td></tr>
            ))}
            {items.length === 0 && <tr><td colSpan={5} className="p-4 text-center text-slate-400">No baseline observations recorded yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
