import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

function MiniLossSvg({ trainHist, valHist }) {
  const pts = (arr, maxV, w, h, pad) =>
    arr.map((v, i) => {
      const x = pad + (arr.length > 1 ? (i / (arr.length - 1)) * (w - 2 * pad) : 0);
      const y = h - pad - (maxV > 0 ? (v / maxV) * (h - 2 * pad) : 0);
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    }).join(' ');
  const all = [...(trainHist || []), ...(valHist || [])];
  if (all.length === 0) return <span className="text-[11px] text-slate-400">No epochs</span>;
  const maxV = Math.max(...all, 1e-6);
  return (
    <svg width="160" height="44" viewBox="0 0 160 44" className="border border-slate-100 rounded bg-slate-50">
      <polyline fill="none" stroke="#2563eb" strokeWidth="1.5" points={pts(trainHist || [], maxV, 160, 44, 4)} />
      <polyline fill="none" stroke="#d97706" strokeWidth="1.5" strokeDasharray="3,2" points={pts(valHist || [], maxV, 160, 44, 4)} />
    </svg>
  );
}

export default function AiiLossCurvesPage({ refreshSignal }) {
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try {
      const res = await apiFetch('/api/v3/anomaly-intelligence/training/jobs?limit=60');
      setJobs(res?.items || []);
    } catch (e) {
      setError(e?.message || 'Failed to load training loss histories.');
    }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Training History &amp; Loss Curves</h1>
        <p className="text-xs text-slate-500">Measured per-epoch train (solid blue) vs validation (dashed amber) losses from real PyTorch runs • Zero fabricated curves</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {jobs.map((j) => {
          const det = j.details || {};
          const tr = det.train_loss_history || [];
          const va = det.val_loss_history || [];
          return (
            <div key={j.job_id} className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm space-y-2">
              <div className="flex items-center justify-between text-xs">
                <span className="font-mono font-semibold text-slate-800">{j.arch}</span>
                <span className="text-[11px] font-mono text-slate-500">s={j.seed} • {j.device_used}</span>
              </div>
              <MiniLossSvg trainHist={tr} valHist={va} />
              <div className="text-[11px] text-slate-600 font-mono">
                ep {j.epochs_completed} (best {j.best_epoch}) • tr {tr[0] ?? '—'}→{tr[tr.length - 1] ?? '—'} • val best {j.best_val_loss ?? '—'}
              </div>
            </div>
          );
        })}
      </div>
      {jobs.length === 0 && !error && <div className="text-xs text-slate-500">No real training histories recorded yet.</div>}
    </div>
  );
}
