import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ChoLearningPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setItems((await apiFetch('/api/v3/cyberheal-orchestration/learning'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load reflective learning records.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Reflective Learning Governance</h1><p className="text-xs text-slate-500">Auto-retrain strictly disabled • Only independently verified fixture/rollback outcomes marked eligible</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Learning ID</th><th className="py-1.5 pr-2">Scenario</th><th className="py-1.5 pr-2">Final State</th><th className="py-1.5 pr-2">Verification</th><th className="py-1.5 pr-2">GT Eligible</th><th className="py-1.5 pr-2">Auto-Retrain</th></tr></thead>
          <tbody>{items.map((l) => (<tr key={l.learning_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono">{l.learning_id}</td><td className="py-1.5 pr-2 font-mono font-bold">{l.scenario_id}</td><td className="py-1.5 pr-2 font-mono">{l.final_state}</td><td className="py-1.5 pr-2 font-mono">{l.verification_result || '—'}</td><td className="py-1.5 pr-2 font-mono">{String(l.supervised_ground_truth_eligible)}</td><td className="py-1.5 pr-2 font-mono">{String(l.auto_retrain_enabled)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
