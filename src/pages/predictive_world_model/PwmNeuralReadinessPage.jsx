import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PwmNeuralReadinessPage({ refreshSignal }) {
  const [runs, setRuns] = useState([]);
  const [sum, setSum] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [r, s] = await Promise.all([
        apiFetch('/api/v3/predictive-world-model/phase9-9d/runs'),
        apiFetch('/api/v3/predictive-world-model/phase9-9d/summary'),
      ]);
      setRuns(r?.items || []); setSum(s);
    } catch (x) { setErr(x?.message || 'Failed to load Phase 9.9D neural results.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const winners = sum?.strongest_by_horizon || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Neural World Model Lab (Phase 9.9D)</h1>
          <p className="text-xs text-slate-500">6 multi-horizon architectures × 3 seeds (CPU-trained) • GPU gate: {sum?.hardware?.gpu_training_gate || 'BLOCKED_RESOURCE'} • Production promotion disabled</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-amber-200 bg-amber-50 text-amber-800 text-xs font-mono font-semibold">
          Device: CPU (GPU BLOCKED_RESOURCE)
        </span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        {['K1', 'K3', 'K5', 'K10'].map((hk) => {
          const w = winners[hk];
          return (
            <div key={hk} className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm">
              <div className="text-[11px] uppercase text-slate-500">Best at {hk}</div>
              <div className="text-sm font-semibold font-mono mt-1 truncate">{w?.winner || '—'}</div>
              <div className="text-xs text-slate-600 font-mono mt-0.5">MAE {w?.mae ?? '—'} ({w?.imp_vs_persist_pct ?? '—'}%)</div>
              <div className="text-[11px] text-amber-700 font-mono mt-0.5">{w?.target_status || 'PENDING'}</div>
            </div>
          );
        })}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Completed Multi-Seed Runs ({runs.length})</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Architecture</th><th className="py-1.5 pr-2">Seed</th><th className="py-1.5 pr-2">Epochs</th><th className="py-1.5 pr-2">dW L2</th><th className="py-1.5 pr-2">K=1 MAE</th><th className="py-1.5 pr-2">K=10 MAE</th><th className="py-1.5 pr-2">K=1 Imp %</th><th className="py-1.5 pr-2">SHA-256</th></tr></thead>
          <tbody>
            {runs.map((r) => (
              <tr key={r.experiment_id} className="border-b border-slate-100">
                <td className="py-1.5 pr-2 font-mono font-medium">{r.arch}</td>
                <td className="py-1.5 pr-2">{r.seed}</td>
                <td className="py-1.5 pr-2">{r.epochs_completed}</td>
                <td className="py-1.5 pr-2 font-mono">{Number(r.param_delta_l2 || 0).toFixed(2)}</td>
                <td className="py-1.5 pr-2 font-mono">{r.k1_mae}</td>
                <td className="py-1.5 pr-2 font-mono">{r.k10_mae}</td>
                <td className="py-1.5 pr-2 font-mono">{r.k1_imp_pct}%</td>
                <td className="py-1.5 pr-2 font-mono text-slate-500">{r.checkpoint_sha256}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
