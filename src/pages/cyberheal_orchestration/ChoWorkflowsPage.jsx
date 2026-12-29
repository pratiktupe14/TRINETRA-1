import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ChoWorkflowsPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [interactive, setInteractive] = useState([]);
  const [kind, setKind] = useState('ALL');
  const [scenId, setScenId] = useState('F05');
  const [actId, setActId] = useState('RESTORE_FIXTURE_BACKUP');
  const [token, setToken] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [w, iw] = await Promise.all([
        apiFetch('/api/v3/cyberheal-orchestration/workflows'),
        apiFetch('/api/v3/cyberheal-orchestration/interactive'),
      ]);
      setItems(w?.items || []);
      setInteractive(iw?.items || []);
    } catch (x) {
      setErr(x?.message || 'Failed to load workflows.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const callOp = async (path, body) => {
    setErr(''); setMsg('');
    try {
      const res = await fetch(`/api/v3/cyberheal-orchestration${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...(token ? { 'X-TRINETRA-Token': token } : {}) },
        body: JSON.stringify(body),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data?.detail || `HTTP ${res.status}`);
      setMsg(`Updated ${data.workflow_id}: state=${data.state}, approval=${data.approval_state}`);
      await load();
    } catch (x) { setErr(x?.message || 'Operation failed'); }
  };

  const shown = kind === 'ALL' ? items : items.filter((w) => w.kind === kind);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Governed Workflows (S01–S30 &amp; Interactive Lab)</h1><p className="text-xs text-slate-500">SQLite-persisted interactive fixture control • Guardian default-deny • Physical-host execution disabled</p></div>
        <select aria-label="Filter scenario kind" value={kind} onChange={(e) => setKind(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (30)</option><option value="FIXTURE">FIXTURE</option><option value="SIM">SIM</option><option value="POLICY_TEST">POLICY_TEST</option><option value="ROLLBACK_TEST">ROLLBACK_TEST</option><option value="HUMAN_REVIEW">HUMAN_REVIEW</option>
        </select>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800">{msg}</div>}

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
        <div className="text-xs font-semibold text-slate-700">Interactive Fixture Workflow Control (Auth Required)</div>
        <div className="flex flex-wrap gap-2 items-center text-xs">
          <select aria-label="Scenario" value={scenId} onChange={(e) => setScenId(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 bg-white">
            <option value="F05">F05 SQLite Backup</option><option value="F02">F02 Invalid Config</option><option value="F04">F04 Corrupt JSON</option><option value="F07">F07 Bad Checksum</option><option value="F19">F19 Rollback</option>
          </select>
          <select aria-label="Action" value={actId} onChange={(e) => setActId(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 bg-white">
            <option value="RESTORE_FIXTURE_BACKUP">RESTORE_FIXTURE_BACKUP</option><option value="RESTORE_FIXTURE_CONFIGURATION">RESTORE_FIXTURE_CONFIGURATION</option><option value="RESTART_DISPOSABLE_FIXTURE">RESTART_DISPOSABLE_FIXTURE</option><option value="UNSUPPORTED_HOST_EXEC">UNSUPPORTED_HOST_EXEC (Test Reject)</option>
          </select>
          <input type="password" aria-label="Operator Token" placeholder="Operator token (X-TRINETRA-Token)" value={token} onChange={(e) => setToken(e.target.value)} className="border border-slate-300 rounded-lg px-2 py-1.5 w-56" />
          <button type="button" onClick={() => callOp('/interactive/create', { scenario_id: scenId, action_id: actId })} className="px-3 py-1.5 rounded-lg bg-blue-600 text-white font-medium hover:bg-blue-700">Create Workflow</button>
        </div>
        {interactive.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Scenario</th><th className="py-1 pr-2">Action</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Approval</th><th className="py-1 pr-2">Verification</th><th className="py-1 pr-2">Controls</th></tr></thead>
              <tbody>{interactive.map((w) => (
                <tr key={w.workflow_id} className="border-b border-slate-100">
                  <td className="py-1.5 pr-2 font-mono">{w.workflow_id}</td><td className="py-1.5 pr-2 font-mono">{w.scenario_id}</td><td className="py-1.5 pr-2 font-mono">{w.action_id}</td><td className="py-1.5 pr-2 font-mono font-medium">{w.state}</td><td className="py-1.5 pr-2 font-mono">{w.approval_state}</td><td className="py-1.5 pr-2 font-mono">{w.verification_result || '—'}</td>
                  <td className="py-1.5 pr-2 space-x-1 whitespace-nowrap">
                    <button type="button" onClick={() => callOp(`/interactive/${w.workflow_id}/approve`, { operator: 'ui_operator' })} className="px-1.5 py-0.5 rounded bg-emerald-100 text-emerald-800">Approve</button>
                    <button type="button" onClick={() => callOp(`/interactive/${w.workflow_id}/reject`, { operator: 'ui_operator' })} className="px-1.5 py-0.5 rounded bg-red-100 text-red-800">Reject</button>
                    <button type="button" onClick={() => callOp(`/interactive/${w.workflow_id}/revoke`, { operator: 'ui_operator' })} className="px-1.5 py-0.5 rounded bg-amber-100 text-amber-800">Revoke</button>
                    <button type="button" onClick={() => callOp(`/interactive/${w.workflow_id}/execute-fixture`, { operator: 'ui_operator' })} className="px-1.5 py-0.5 rounded bg-blue-100 text-blue-800">Run Fixture</button>
                    <button type="button" onClick={() => callOp(`/interactive/${w.workflow_id}/rollback`, { operator: 'ui_operator' })} className="px-1.5 py-0.5 rounded bg-purple-100 text-purple-800">Rollback</button>
                  </td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <div className="text-xs font-semibold text-slate-700 mb-2">Baseline Scenario Runs (S01–S30)</div>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">ID</th><th className="py-1.5 pr-2">Kind</th><th className="py-1.5 pr-2">Scenario</th><th className="py-1.5 pr-2">Guardian</th><th className="py-1.5 pr-2">Final State</th><th className="py-1.5 pr-2">Verification</th><th className="py-1.5 pr-2">ms</th></tr></thead>
          <tbody>{shown.map((w) => (<tr key={w.workflow_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{w.scenario_id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{w.kind}</td><td className="py-1.5 pr-2">{w.title}</td><td className="py-1.5 pr-2 font-mono">{w.guardian_decision}</td><td className="py-1.5 pr-2 font-mono font-medium">{w.final_state}</td><td className="py-1.5 pr-2 font-mono">{w.verification_result || '—'}</td><td className="py-1.5 pr-2 font-mono">{w.duration_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
