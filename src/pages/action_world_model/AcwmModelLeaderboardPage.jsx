import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AcwmModelLeaderboardPage({ refreshSignal }) {
  const [lb, setLb] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setLb(await apiFetch('/api/v3/action-world-model/leaderboard')); }
    catch (x) { setErr(x?.message || 'Failed to load model leaderboard.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const base = lb?.baselines || [];
  const runs = lb?.neural_runs || [];
  const p78 = lb?.phase7_8_reproduction?.reproduced || {};
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Action-Conditioned Model Leaderboard</h1><p className="text-xs text-slate-500">Phase 7.8 reproduction, AC_B0–AC_B6 baselines, shuffled-action negative control &amp; 18 CPU neural checkpoints (AC_N1–AC_N6 × 3 seeds)</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-xs text-blue-900 font-mono">
        Phase 7.8 Repro ({lb?.phase7_8_reproduction?.records ?? 0} recs): Persist={p78.b0_persistence?.mae ?? '—'} | StateOnly={p78.b2_state_only_ablation?.mae ?? '—'} | State+Action={p78.b2_state_plus_action?.mae ?? '—'} ({p78.improvement_vs_persistence_pct ?? '—'}% vs persist)
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Baselines &amp; Ablations ({base.length})</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Model</th><th className="py-1.5 pr-2">Eval Set</th><th className="py-1.5 pr-2">MAE</th><th className="py-1.5 pr-2">RMSE</th><th className="py-1.5 pr-2">Imp %</th><th className="py-1.5 pr-2">MASE</th></tr></thead>
          <tbody>{base.map((b, i) => (<tr key={`${b.model}_${b.eval_set}_${i}`} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{b.model}</td><td className="py-1.5 pr-2 font-mono">{b.eval_set}</td><td className="py-1.5 pr-2 font-mono">{b.mae}</td><td className="py-1.5 pr-2 font-mono">{b.rmse}</td><td className="py-1.5 pr-2 font-mono">{b.imp_vs_persist_pct}%</td><td className="py-1.5 pr-2 font-mono">{b.mase}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Trained Neural Runs ({runs.length})</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Arch</th><th className="py-1.5 pr-2">Seed</th><th className="py-1.5 pr-2">Best Ep</th><th className="py-1.5 pr-2">Test MAE</th><th className="py-1.5 pr-2">Imp %</th><th className="py-1.5 pr-2">Unseen MAE</th><th className="py-1.5 pr-2">SHA-256</th></tr></thead>
          <tbody>{runs.map((r) => (<tr key={r.run_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{r.arch}</td><td className="py-1.5 pr-2">{r.seed}</td><td className="py-1.5 pr-2">{r.best_epoch}/{r.epochs}</td><td className="py-1.5 pr-2 font-mono">{r.test_mae}</td><td className="py-1.5 pr-2 font-mono">{r.test_imp_pct}%</td><td className="py-1.5 pr-2 font-mono">{r.unseen_mae}</td><td className="py-1.5 pr-2 font-mono text-slate-500">{String(r.checkpoint_sha256 || '').slice(0, 10)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
