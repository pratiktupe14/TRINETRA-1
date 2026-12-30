import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function IgvZeroTrustPage({ refreshSignal }) {
  const [evals, setEvals] = useState([]);
  const [mfa, setMfa] = useState('REGISTERED');
  const [sens, setSens] = useState('CRITICAL');
  const [posture, setPosture] = useState('COMPLIANT');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setEvals((await apiFetch('/api/v3/identity-governance/policy-evals'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load policy evaluations.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const runSim = async () => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/identity-governance/zero-trust/evaluate', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ identity_assurance: 'HIGH', mfa_state: mfa, device_posture: posture, resource_sensitivity: sens, authorized: true }),
      });
      setMsg(`${r?.eval_id} -> ${r?.outcome} (enforced_live=false)`);
      await load();
    } catch (x) { setErr(x?.message || 'Zero Trust sim failed.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Zero Trust Policy Simulator</h1>
        <p className="text-xs text-slate-500">Deterministic policy evaluation; fails closed on unknown critical evidence; NEVER enforces on live enterprise directories</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <select aria-label="MFA State" value={mfa} onChange={(e) => setMfa(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option>ENFORCED</option><option>REGISTERED</option><option>NOT_REGISTERED</option><option>EXEMPT</option><option>UNKNOWN</option>
        </select>
        <select aria-label="Sensitivity" value={sens} onChange={(e) => setSens(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option>LOW</option><option>MEDIUM</option><option>HIGH</option><option>CRITICAL</option>
        </select>
        <select aria-label="Device Posture" value={posture} onChange={(e) => setPosture(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option>COMPLIANT</option><option>NON_COMPLIANT</option><option>UNKNOWN</option>
        </select>
        <button onClick={runSim} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Simulate Decision</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Eval ID</th><th className="py-1 pr-2">Outcome</th><th className="py-1 pr-2">Reasons</th><th className="py-1 pr-2">Live</th></tr></thead>
          <tbody>{evals.map((e) => (<tr key={e.eval_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{e.eval_id}</td><td className="py-1.5 pr-2 font-mono">{e.outcome}</td><td className="py-1.5 pr-2 text-slate-600">{(e.reasons || []).join('; ')}</td><td className="py-1.5 pr-2 font-mono">{String(e.enforced_live)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
