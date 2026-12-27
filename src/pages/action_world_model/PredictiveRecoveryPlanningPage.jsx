import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PredictiveRecoveryPlanningPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        setOv(await apiFetch('/api/v1/action-world-model/overview'));
      } catch (e) {
        setError(e?.message || 'Failed to load recovery planning');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading Predictive Recovery Planning…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Predictive Recovery Planning</h1>
        <p className="text-xs text-slate-500">World Model predicts • Digital Twin represents • Guardian independently authorizes • Autonomous execution: {String(ov?.autonomous_execution_enabled)}</p>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs text-slate-600 space-y-2">
        <div><strong>Safety Boundary:</strong> No model prediction can override Guardian or trigger host recovery directly.</div>
        <div><strong>Legacy 280-D Network Model Modified:</strong> {String(ov?.legacy_280d_model_modified)}</div>
      </div>
    </div>
  );
}
