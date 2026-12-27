import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ActionWorldModelPage({ refreshSignal }) {
  const [evals, setEvals] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/action-world-model/evaluations');
        setEvals(res?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load evaluations');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading Action-Conditioned World Model…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Action-Conditioned World Model</h1>
        <p className="text-xs text-slate-500">P(future state | history, do(action), context) • Advisory only • GPU neural H1–H3 deferred under resource gate</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
        {evals.length === 0 ? (
          <div className="text-slate-500">No held-out evaluations stored yet. Run the lab via operator-authenticated API.</div>
        ) : evals.map((ev, i) => (
          <div key={i} className="border border-slate-200 rounded-lg p-3 grid grid-cols-2 sm:grid-cols-4 gap-2">
            <div><span className="text-slate-500">B0 MAE:</span> <span className="font-mono">{ev.b0_persistence?.mae}</span></div>
            <div><span className="text-slate-500">State-Only MAE:</span> <span className="font-mono">{ev.b2_state_only_ablation?.mae}</span></div>
            <div><span className="text-slate-500">B2 State+Action MAE:</span> <span className="font-mono font-semibold">{ev.b2_state_plus_action?.mae}</span></div>
            <div><span className="text-slate-500">vs Persistence:</span> <span className="font-mono text-emerald-700">{ev.improvement_vs_persistence_pct}%</span></div>
          </div>
        ))}
      </div>
    </div>
  );
}
