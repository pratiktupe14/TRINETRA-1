import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SciApprovalsLabPage({ refreshSignal }) {
  const [plans, setPlans] = useState([]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setPlans((await apiFetch('/api/v3/source-code-intelligence/repair-plans'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load repair plans.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const act = async (action, planId) => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch(`/api/v3/source-code-intelligence/repair-plans/${action}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ plan_id: planId, operator: 'human_reviewer' }) });
      setMsg(`${planId} -> ${r?.state}`);
      await load();
    } catch (x) { setErr(x?.message || `Action ${action} failed.`); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Guardian Approvals, Fixture Lab &amp; Rollback</h1>
        <p className="text-xs text-slate-500">Mandatory Phase 9.13 backup before fixture mutation; TRINETRA repo patching strictly blocked; 14 canonical CyberHeal roles reused</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        {plans.length === 0 ? (
          <div className="text-xs text-slate-500">No repair plans yet. Propose one from the Patch Comparison Studio.</div>
        ) : (
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Plan ID</th><th className="py-1 pr-2">Project</th><th className="py-1 pr-2">Template</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Approval</th><th className="py-1 pr-2">Actions</th></tr></thead>
            <tbody>{plans.map((p) => (
              <tr key={p.plan_id} className="border-b border-slate-100">
                <td className="py-1.5 pr-2 font-mono font-semibold">{p.plan_id}</td>
                <td className="py-1.5 pr-2 font-mono">{p.project_id}</td>
                <td className="py-1.5 pr-2 font-mono">{p.template_id}</td>
                <td className="py-1.5 pr-2 font-mono">{p.state}</td>
                <td className="py-1.5 pr-2 font-mono">{p.approval_state}</td>
                <td className="py-1.5 pr-2 flex flex-wrap gap-1">
                  <button onClick={() => act('approve', p.plan_id)} className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[11px]">Approve</button>
                  <button onClick={() => act('reject', p.plan_id)} className="px-2 py-0.5 rounded bg-rose-600 text-white text-[11px]">Reject</button>
                  <button onClick={() => act('apply', p.plan_id)} className="px-2 py-0.5 rounded bg-blue-600 text-white text-[11px]">Apply Fixture</button>
                  <button onClick={() => act('rollback', p.plan_id)} className="px-2 py-0.5 rounded bg-amber-600 text-white text-[11px]">Rollback</button>
                </td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </div>
  );
}
