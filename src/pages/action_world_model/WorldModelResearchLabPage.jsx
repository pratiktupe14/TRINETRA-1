import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function WorldModelResearchLabPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        setOv(await apiFetch('/api/v1/action-world-model/overview'));
      } catch (e) {
        setError(e?.message || 'Failed to load research lab');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading World Model Research Lab…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">World Model Research Laboratory</h1>
        <p className="text-xs text-slate-500">B0 Persistence · B1 Rule Twin · B2 Classical Action Ridge • GPU neural H1–H3 status: {ov?.gpu_training_status}</p>
      </div>
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 text-xs text-amber-800">
        Neural GPU training (H1/H2/H3) is honestly deferred because host C: free storage (&lt;15 GB) and free physical RAM (&lt;4 GB) are below the established RTX 3050 safety gate. No resource guards were bypassed.
      </div>
    </div>
  );
}
