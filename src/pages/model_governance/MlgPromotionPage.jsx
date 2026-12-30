import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function MlgPromotionPage({ refreshSignal }) {
  const [promos, setPromos] = useState([]);
  const [rollbacks, setRollbacks] = useState([]);
  const [ptr, setPtr] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [p, r] = await Promise.all([
        apiFetch('/api/v3/model-governance/promotions'),
        apiFetch('/api/v3/model-governance/rollbacks'),
      ]);
      setPromos(p.items || []); setPtr(p.pointer || ''); setRollbacks(r.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load promotions & rollbacks.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const evalPromo = async (scope) => {
    setMsg(''); setErr('');
    try {
      const d = await apiFetch('/api/v3/model-governance/promotions/evaluate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model_id: 'p99bc_b6_ridge_residual_k1_cic17', target_scope: scope }),
      });
      setMsg(`Promotion (${scope}): ${d.to_state} — ${d.rationale}`);
      load();
    } catch (x) { setMsg(`Blocked as expected (${scope}): ${x?.message || 'HTTP 403'}`); load(); }
  };

  const doRollback = async () => {
    setMsg(''); setErr('');
    try {
      const d = await apiFetch('/api/v3/model-governance/rollbacks/execute', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ restore_to: 'B0_Persistence_ref', reason: 'UI verified research rollback' }),
      });
      setMsg(`Rolled back research pointer: ${d.previous_pointer} -> ${d.restored_pointer} (operational_touched=${d.operational_artifacts_touched})`);
      load();
    } catch (x) { setErr(x?.message || 'Rollback failed.'); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Guardian Model Approval, Research Promotion &amp; Rollback Centre</h1>
          <p className="text-xs text-slate-500">Current research champion pointer: <strong className="font-mono">{ptr || '…'}</strong> · PRODUCTION_PROMOTION_ENABLED=False</p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <button onClick={() => evalPromo('RESEARCH_ONLY')} className="text-xs px-2.5 py-1.5 rounded bg-blue-600 text-white">Eval Research Promo</button>
          <button onClick={() => evalPromo('PRODUCTION')} className="text-xs px-2.5 py-1.5 rounded bg-red-600 text-white">Test Prod Block (403)</button>
          <button onClick={doRollback} className="text-xs px-2.5 py-1.5 rounded bg-slate-900 text-white">Rollback Research Ptr</button>
        </div>
      </div>
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800">{msg}</div>}
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Promotion Decisions ({promos.length})</h2>
          <table className="w-full text-[11px] text-left border-collapse font-mono">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Scope</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Prod Blocked</th></tr></thead>
            <tbody>{promos.map((p) => (<tr key={p.decision_id} className="border-b border-slate-100"><td className="py-1 pr-2">{p.decision_id}</td><td className="py-1 pr-2">{p.target_scope}</td><td className="py-1 pr-2">{p.to_state}</td><td className="py-1 pr-2">{String(p.production_promotion_blocked)}</td></tr>))}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-800 uppercase mb-2">Research Rollback History ({rollbacks.length})</h2>
          <table className="w-full text-[11px] text-left border-collapse font-mono">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Rollback</th><th className="py-1 pr-2">From</th><th className="py-1 pr-2">To</th><th className="py-1 pr-2">Reason</th></tr></thead>
            <tbody>{rollbacks.map((r) => (<tr key={r.rollback_id} className="border-b border-slate-100"><td className="py-1 pr-2">{r.rollback_id}</td><td className="py-1 pr-2">{r.prev_champion}</td><td className="py-1 pr-2">{r.restored_champion}</td><td className="py-1 pr-2 font-sans">{r.reason}</td></tr>))}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
