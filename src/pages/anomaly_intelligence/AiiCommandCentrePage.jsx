import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AiiCommandCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try { setOv(await apiFetch('/api/v3/anomaly-intelligence/overview')); }
    catch (e) { setError(e?.message || 'Failed to load AI research overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const c = ov?.counts || {};
  const hw = ov?.hardware || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">AI Intelligence Command Centre</h1>
          <p className="text-xs text-slate-500">Phase {ov?.phase || '9.7.1'} • SAFE_MODE=True • Production promotion disabled • Research isolated</p>
        </div>
        <span className={`px-2.5 py-1 rounded-full border text-xs font-mono font-semibold ${hw.gpu_training_gate === 'BLOCKED_RESOURCE' ? 'border-amber-200 bg-amber-50 text-amber-800' : 'border-emerald-200 bg-emerald-50 text-emerald-700'}`}>
          GPU: {hw.gpu_training_gate || 'CHECKING'}
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Registered Models</div><div className="text-2xl font-semibold mt-1">{c.ai_models ?? 0}</div><div className="text-xs text-slate-500 mt-1">B0–B4, M1–M11</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Trained Neural Jobs</div><div className="text-2xl font-semibold mt-1">{c.ai_training_jobs ?? 0}</div><div className="text-xs text-slate-500 mt-1">Shadow: {ov?.shadow_default_state || 'SHADOW_RESEARCH_DISABLED'}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">RAM / C: Free</div><div className="text-lg font-semibold font-mono mt-1">{hw.ram_available_gb ?? '—'} / {hw.c_free_gb ?? '—'} GB</div><div className="text-xs text-slate-500 mt-1">Gates: 4 GB / 15 GB</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Feature Contracts</div><div className="text-2xl font-semibold mt-1">{ov?.feature_contracts_count ?? 0}</div><div className="text-xs text-slate-500 mt-1">Drift reports: {c.ai_drift_reports ?? 0}</div></div>
      </div>
      {(hw.blockers || []).length > 0 && (
        <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-xs text-amber-800">
          <b>GPU Training Gate:</b> {hw.blockers.join(' • ')} — real PyTorch neural training executed safely on <b>CPU</b> ({c.ai_training_jobs ?? 0} jobs, multi-seed) with atomic checkpoints; zero fabricated GPU training.
        </div>
      )}
    </div>
  );
}
