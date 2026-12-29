import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ArScenariosPage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [rec, setRec] = useState(null);
  const [ist, setIst] = useState({ fixtures: [], plans: [] });
  const [cat, setCat] = useState('ALL');
  const [appName, setAppName] = useState('DemoPyFixture');
  const [runtime, setRuntime] = useState('Python');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [s, r, i] = await Promise.all([
        apiFetch('/api/v3/application-recovery/scenarios'),
        apiFetch('/api/v3/application-recovery/reconciliation'),
        apiFetch('/api/v3/application-recovery/interactive'),
      ]);
      setRows(s?.items || []);
      setRec(r || null);
      setIst(i || { fixtures: [], plans: [] });
    } catch (x) {
      setErr(x?.message || 'Failed to load AR01–AR40 scenarios.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const act = async (path, body, okMsg) => {
    setErr(''); setMsg('');
    try {
      await apiFetch(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      setMsg(okMsg);
      await load();
    } catch (x) { setErr(x?.message || 'Operation failed'); }
  };

  const shown = cat === 'ALL' ? rows : rows.filter((r) => r.category === cat);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Controlled Recovery Scenarios &amp; Interactive Lifecycle (AR01–AR40)</h1>
          <p className="text-xs text-slate-500">Phase 9.12.1 mutually exclusive reconciliation + SQLite-persisted interactive fixture recovery (host disabled)</p>
        </div>
        <select aria-label="Filter category" value={cat} onChange={(e) => setCat(e.target.value)} className="text-xs border border-slate-300 rounded-lg px-2.5 py-1.5 bg-white">
          <option value="ALL">All (40)</option><option value="MEASURED_FIXTURE">MEASURED_FIXTURE</option><option value="ROLLBACK_TEST">ROLLBACK_TEST</option><option value="POLICY_TEST">POLICY_TEST</option><option value="SIMULATED">SIMULATED</option><option value="UNAVAILABLE_RUNTIME">UNAVAILABLE_RUNTIME</option>
        </select>
      </div>

      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}

      {rec?.denominator_explanation && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <h2 className="text-xs font-semibold text-slate-800 uppercase tracking-wide">14/18 Denominator Reconciliation (No Overall Rate Claimed)</h2>
          <p className="text-xs text-slate-600">{rec.denominator_explanation.explanation}</p>
          <div className="flex flex-wrap gap-2 text-[11px] font-mono">
            {Object.entries(rec.mutually_exclusive_counts || {}).map(([k, v]) => (
              <span key={k} className="px-2 py-0.5 rounded bg-slate-100 border border-slate-200 text-slate-700">{k}: {v}</span>
            ))}
          </div>
        </div>
      )}

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-semibold text-slate-800 uppercase tracking-wide">Interactive Disposable Fixture Recovery (SQLite Persisted)</h2>
          <div className="flex flex-wrap gap-2">
            <input aria-label="Fixture app name" value={appName} onChange={(e) => setAppName(e.target.value)} className="text-xs border border-slate-300 rounded px-2 py-1" placeholder="App fixture name" />
            <select aria-label="Fixture runtime" value={runtime} onChange={(e) => setRuntime(e.target.value)} className="text-xs border border-slate-300 rounded px-2 py-1 bg-white">
              <option>Python</option><option>FastAPI</option><option>Node.js</option><option>React</option><option>SQLite</option>
            </select>
            <button onClick={() => act('/api/v3/application-recovery/interactive/register', { app_name: appName, runtime_type: runtime }, 'Registered approved research fixture.')} className="text-xs px-3 py-1 rounded bg-slate-900 text-white hover:bg-slate-800">Register Fixture</button>
          </div>
        </div>

        {ist.fixtures?.length > 0 && (
          <div className="text-xs space-y-1">
            <div className="font-semibold text-slate-600">Registered Fixtures ({ist.fixtures.length})</div>
            <div className="flex flex-wrap gap-2">
              {ist.fixtures.map((f) => (
                <div key={f.fixture_id} className="flex items-center gap-2 px-2.5 py-1.5 rounded border border-slate-200 bg-slate-50">
                  <span className="font-mono font-semibold">{f.app_name}</span>
                  <span className="text-slate-500">({f.runtime_type} · {f.state})</span>
                  <button onClick={() => act('/api/v3/application-recovery/interactive/plan', { fixture_id: f.fixture_id }, 'Created recovery plan.')} className="px-2 py-0.5 rounded bg-blue-600 text-white text-[11px]">Create Plan</button>
                </div>
              ))}
            </div>
          </div>
        )}

        {ist.plans?.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs text-left border-collapse">
              <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Plan</th><th className="py-1 pr-2">Fixture</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Approval</th><th className="py-1 pr-2">Verify</th><th className="py-1 pr-2">Actions</th></tr></thead>
              <tbody>
                {ist.plans.map((p) => (
                  <tr key={p.plan_id} className="border-b border-slate-100">
                    <td className="py-1.5 pr-2 font-mono">{p.plan_id}</td>
                    <td className="py-1.5 pr-2 font-mono">{p.fixture_id}</td>
                    <td className="py-1.5 pr-2 font-mono font-medium">{p.state}</td>
                    <td className="py-1.5 pr-2 font-mono">{p.approval_state}</td>
                    <td className="py-1.5 pr-2 font-mono">{p.verification_status || '-'}</td>
                    <td className="py-1.5 pr-2 flex flex-wrap gap-1">
                      <button onClick={() => act('/api/v3/application-recovery/interactive/guardian-review', { plan_id: p.plan_id }, 'Guardian review completed.')} className="px-2 py-0.5 rounded bg-slate-200 text-slate-800 text-[11px]">Guardian</button>
                      <button onClick={() => act('/api/v3/application-recovery/interactive/approve', { plan_id: p.plan_id, operator: 'human_reviewer' }, 'Approved plan.')} className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[11px]">Approve</button>
                      <button onClick={() => act('/api/v3/application-recovery/interactive/reject', { plan_id: p.plan_id, operator: 'human_reviewer', reason: 'Operator declined' }, 'Rejected plan.')} className="px-2 py-0.5 rounded bg-rose-600 text-white text-[11px]">Reject</button>
                      <button onClick={() => act('/api/v3/application-recovery/interactive/execute', { plan_id: p.plan_id }, 'Executed & verified fixture recovery.')} className="px-2 py-0.5 rounded bg-blue-600 text-white text-[11px]">Execute &amp; Verify</button>
                      <button onClick={() => act('/api/v3/application-recovery/interactive/rollback', { plan_id: p.plan_id, operator: 'human_reviewer' }, 'Rolled back fixture.')} className="px-2 py-0.5 rounded bg-amber-600 text-white text-[11px]">Rollback</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">ID</th><th className="py-1.5 pr-2">Category</th><th className="py-1.5 pr-2">Title</th><th className="py-1.5 pr-2">Status</th><th className="py-1.5 pr-2">Evidence</th><th className="py-1.5 pr-2">ms</th></tr></thead>
          <tbody>{shown.map((r) => (<tr key={r.id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-bold">{r.id}</td><td className="py-1.5 pr-2 font-mono text-[11px]">{r.category}</td><td className="py-1.5 pr-2">{r.title}</td><td className="py-1.5 pr-2 font-mono font-medium">{r.status}</td><td className="py-1.5 pr-2 font-mono text-slate-600">{r.evidence}</td><td className="py-1.5 pr-2 font-mono">{r.duration_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
