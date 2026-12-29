import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PwmOverviewPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [ext, setExt] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [o, e] = await Promise.all([
        apiFetch('/api/v3/predictive-world-model/overview'),
        apiFetch('/api/v3/predictive-world-model/external-generalization'),
      ]);
      setOv(o); setExt(e);
    } catch (x) { setErr(x?.message || 'Failed to load predictive research overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Predictive World Model Research</h1>
          <p className="text-xs text-slate-500">Phase {ov?.phase || '9.9B-9.9C'} • CPU-only baselines • SAFE_MODE=True • Phase 9.9D GPU training NOT started</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-blue-200 bg-blue-50 text-blue-700 text-xs font-mono font-semibold">
          GPU Training: {ov?.gpu_training_activated ? 'ACTIVE' : 'DISABLED'}
        </span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Verified Datasets</div><div className="text-2xl font-semibold mt-1">{ov?.dataset_count ?? 0}</div><div className="text-xs text-slate-500 mt-1">CIC17, CSE18, CTU13</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Horizon Evaluations</div><div className="text-2xl font-semibold mt-1">{ov?.horizon_evals_count ?? 0}</div><div className="text-xs text-slate-500 mt-1">K = 1, 3, 5, 10</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">External CSE18 MAE</div><div className="text-2xl font-semibold font-mono mt-1">{ext?.mae ?? '—'}</div><div className="text-xs text-slate-500 mt-1">vs persist {ext?.persistence_mae ?? '—'}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Promotion Gate</div><div className="text-lg font-semibold font-mono mt-1 text-amber-700">LOCKED</div><div className="text-xs text-slate-500 mt-1">production_promotion=false</div></div>
      </div>
    </div>
  );
}
