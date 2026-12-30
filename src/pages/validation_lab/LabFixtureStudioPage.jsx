import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function LabFixtureStudioPage({ refreshSignal }) {
  const [runs, setRuns] = useState([]);
  const [sc, setSc] = useState('config_json');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setRuns((await apiFetch('/api/v3/validation-lab/recoveries')).items || []); }
    catch (x) { setErr(x?.message || 'Failed to load fixture recovery runs.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const runFix = async () => {
    setErr(''); setMsg('');
    try {
      const d = await apiFetch('/api/v3/validation-lab/fixtures/run', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario_type: sc }),
      });
      setMsg(`Fixture ${d.run_id}: ${d.status} (${d.total_ms} ms, unrelated_preserved=${d.unrelated_preserved}, host_cmds=0)`);
      load();
    } catch (x) { setErr(x?.message || 'Fixture run failed.'); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Controlled Fixture Recovery Studio (LOCAL FIXTURE)</h1>
          <p className="text-xs text-slate-500">16-step app-owned temp dir transaction · Independent checksum/SQLite/JSON verification · Never guest/host</p>
        </div>
        <div className="flex gap-2">
          <select value={sc} onChange={(e) => setSc(e.target.value)} className="text-xs border border-slate-300 rounded px-2 py-1 bg-white">
            <option value="config_json">config_json</option>
            <option value="missing_file">missing_file</option>
            <option value="sqlite">sqlite</option>
          </select>
          <button onClick={runFix} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Run Approved Fixture</button>
        </div>
      </div>
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800">{msg}</div>}
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-[11px] text-left border-collapse font-mono">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Run ID</th><th className="py-1 pr-2">Scenario</th><th className="py-1 pr-2">Status</th><th className="py-1 pr-2">Unrelated Kept</th><th className="py-1 pr-2">Total ms</th></tr></thead>
          <tbody>{runs.length === 0 ? <tr><td colSpan={5} className="py-3 font-sans text-slate-500">No fixture runs recorded yet.</td></tr> : runs.map((r) => (<tr key={r.run_id} className="border-b border-slate-100"><td className="py-1 pr-2">{r.run_id}</td><td className="py-1 pr-2">{r.scenario_type}</td><td className="py-1 pr-2 text-emerald-700 font-semibold">{r.status}</td><td className="py-1 pr-2">{String(r.unrelated_preserved)}</td><td className="py-1 pr-2">{r.total_ms}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
