import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ChoWorkflowsPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [kind, setKind] = useState('ALL');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setItems((await apiFetch('/api/v3/cyberheal-orchestration/workflows'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load S01–S30 workflows.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const shown = kind === 'ALL' ? items : items.filter((w) => w.kind === kind);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Governed Workflows (S01–S30)</h1><p className="text-xs text-slate-500">24-state machine • Separate evidence categories • Independent VerifierAgent checks</p></div>
        <select aria-label="Filter scenario kind" value={kind} onChange={(e) => setKind(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (30)</option><option value="FIXTURE">FIXTURE</option><option value="SIM">SIM</option><option value="POLICY_TEST">POLICY_TEST</option><option value="ROLLBACK_TEST">ROLLBACK_TEST</option><option value="HUMAN_REVIEW">HUMAN_REVIEW</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">ID</th><th className="py-1.5 pr-2">Kind</th><th className="py-1.5 pr-2">Scenario</th><th className="py-1.5 pr-2">Guardian</th><th className="py-1.5 pr-2">Final State</th><th className="py-1.5 pr-2">Verification</th><th className="py-1.5 pr-2">ms</th></tr></thead>
          <tbody>{shown.map((w) => (<tr key={w.workflow_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{w.scenario_id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{w.kind}</td><td className="py-1.5 pr-2">{w.title}</td><td className="py-1.5 pr-2 font-mono">{w.guardian_decision}</td><td className="py-1.5 pr-2 font-mono font-medium">{w.final_state}</td><td className="py-1.5 pr-2 font-mono">{w.verification_result || '—'}</td><td className="py-1.5 pr-2 font-mono">{w.duration_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
