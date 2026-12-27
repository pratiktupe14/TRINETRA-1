import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function CyberDigitalTwinPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [twins, setTwins] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const [o, t] = await Promise.all([
          apiFetch('/api/v1/action-world-model/overview'),
          apiFetch('/api/v1/action-world-model/twins'),
        ]);
        setOv(o);
        setTwins(t?.items || []);
      } catch (e) {
        setError(e?.message || 'Failed to load Cyber Digital Twin');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading Cyber Digital Twin…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Cyber Digital Twin</h1>
        <p className="text-xs text-slate-500">Modular network / endpoint / security / context state • Separate from legacy 280-D model • Research-only</p>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Twin Snapshots</div><div className="text-xl font-semibold text-slate-900 mt-1">{ov?.twin_snapshots_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Experiences</div><div className="text-xl font-semibold text-slate-900 mt-1">{ov?.experiences_count ?? 0}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">Autonomous Exec</div><div className="text-sm font-semibold text-emerald-700 mt-2">DISABLED</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-xs text-slate-500 uppercase">GPU Training</div><div className="text-xs font-semibold text-amber-700 mt-2">{ov?.gpu_training_status}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs text-slate-600">
        {twins.length === 0 ? 'No Cyber Digital Twin snapshots persisted yet.' : `${twins.length} modular twin snapshots loaded.`}
      </div>
    </div>
  );
}
