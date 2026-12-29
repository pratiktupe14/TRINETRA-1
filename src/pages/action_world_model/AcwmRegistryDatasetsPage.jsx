import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function AcwmRegistryDatasetsPage({ refreshSignal }) {
  const [actions, setActions] = useState([]);
  const [scenarios, setScenarios] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [a, s] = await Promise.all([apiFetch('/api/v3/action-world-model/actions'), apiFetch('/api/v3/action-world-model/scenarios')]);
      setActions(a?.items || []); setScenarios(s?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load action/scenario registries.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Action &amp; Scenario Registries (F01–F20)</h1><p className="text-xs text-slate-500">15 typed controlled actions (unsupported fail closed) • 20 benign disposable fixture &amp; simulation scenarios</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Defensive Action Registry ({actions.length})</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Action ID</th><th className="py-1.5 pr-2">Env</th><th className="py-1.5 pr-2">Risk</th><th className="py-1.5 pr-2">Auth</th><th className="py-1.5 pr-2">Eligibility</th></tr></thead>
          <tbody>{actions.map((a) => (<tr key={a.action_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{a.action_id}</td><td className="py-1.5 pr-2 font-mono">{a.supported_environment}</td><td className="py-1.5 pr-2">{a.risk_classification}</td><td className="py-1.5 pr-2 font-mono">{a.authorization_requirements}</td><td className="py-1.5 pr-2 font-mono">{a.execution_eligibility}</td></tr>))}</tbody>
        </table>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Controlled Fixture Scenarios ({scenarios.length})</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">ID</th><th className="py-1.5 pr-2">Name</th><th className="py-1.5 pr-2">Mode</th><th className="py-1.5 pr-2">Best Action</th><th className="py-1.5 pr-2">Alt Action</th></tr></thead>
          <tbody>{scenarios.map((s) => (<tr key={s.id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{s.id}</td><td className="py-1.5 pr-2">{s.name}</td><td className="py-1.5 pr-2 font-mono">{s.mode}</td><td className="py-1.5 pr-2 font-mono">{s.best_action}</td><td className="py-1.5 pr-2 font-mono">{s.alt_action}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
