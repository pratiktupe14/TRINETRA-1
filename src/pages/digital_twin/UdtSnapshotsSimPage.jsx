import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UdtSnapshotsSimPage({ refreshSignal }) {
  const [snaps, setSnaps] = useState([]);
  const [sims, setSims] = useState([]);
  const [scenarios, setScenarios] = useState([]);
  const [sc, setSc] = useState('database_unavailable');
  const [tgt, setTgt] = useState('db_sqlite_01');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [sn, sm, scs] = await Promise.all([
        apiFetch('/api/v3/digital-twin/snapshots'),
        apiFetch('/api/v3/digital-twin/simulations'),
        apiFetch('/api/v3/digital-twin/scenarios'),
      ]);
      setSnaps(sn?.items || []); setSims(sm?.items || []); setScenarios(scs?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load snapshots/simulations.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const takeSnap = async () => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/digital-twin/snapshots/create', { method: 'POST' });
      setMsg(`Snapshot created: ${r?.snapshot_id} (${r?.snapshot_hash?.slice(0, 12)})`);
      await load();
    } catch (x) { setErr(x?.message || 'Snapshot failed.'); }
  };

  const runSim = async () => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/digital-twin/simulations/run', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ scenario_id: sc, target_entity_id: tgt }) });
      setMsg(`Simulation ${r?.simulation_id}: critical_preserved=${String(r?.critical_services_preserved)}, impacted=${(r?.impacted_entities || []).length}`);
      await load();
    } catch (x) { setErr(x?.message || 'Simulation failed.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">State Snapshots &amp; What-If Simulation Studio</h1>
        <p className="text-xs text-slate-500">Copy-on-write immutable snapshots; observed state never mutated; 0 packets &amp; 0 host commands</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <button onClick={takeSnap} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Create Snapshot</button>
        <select aria-label="Simulation scenario" value={sc} onChange={(e) => setSc(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          {(scenarios.length ? scenarios : ['database_unavailable']).map((x) => (<option key={x} value={x}>{x}</option>))}
        </select>
        <select aria-label="Target entity" value={tgt} onChange={(e) => setTgt(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option value="db_sqlite_01">db_sqlite_01</option><option value="app_api_01">app_api_01</option><option value="ep_win_01">ep_win_01</option><option value="bkp_full_01">bkp_full_01</option><option value="id_svc_01">id_svc_01</option>
        </select>
        <button onClick={runSim} className="text-xs px-3 py-1.5 rounded bg-cyan-700 text-white">Run What-If Sim</button>
      </div>
      <div className="grid md:grid-cols-2 gap-3 text-xs">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="font-semibold text-slate-700 mb-2 uppercase">Snapshots ({snaps.length})</h2>
          <table className="w-full text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Snapshot</th><th className="py-1 pr-2">Ver</th><th className="py-1 pr-2">Entities</th><th className="py-1 pr-2">Hash</th></tr></thead>
            <tbody>{snaps.map((s) => (<tr key={s.snapshot_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono">{s.snapshot_id}</td><td className="py-1 pr-2 font-mono">{s.version}</td><td className="py-1 pr-2 font-mono">{s.entity_count}</td><td className="py-1 pr-2 font-mono text-[11px]">{s.snapshot_hash?.slice(0, 12)}</td></tr>))}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="font-semibold text-slate-700 mb-2 uppercase">Simulations ({sims.length})</h2>
          <table className="w-full text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Sim ID</th><th className="py-1 pr-2">Scenario</th><th className="py-1 pr-2">Crit Safe</th><th className="py-1 pr-2">Impacted</th></tr></thead>
            <tbody>{sims.map((s) => (<tr key={s.simulation_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono">{s.simulation_id}</td><td className="py-1 pr-2 font-mono">{s.scenario_id}</td><td className="py-1 pr-2 font-mono">{String(s.critical_services_preserved)}</td><td className="py-1 pr-2 font-mono">{(s.impacted_entities || []).length}</td></tr>))}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
