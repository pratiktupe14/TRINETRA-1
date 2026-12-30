import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EprFalsePositivePage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [fid, setFid] = useState('fnd_demo_01');
  const [st, setSt] = useState('FALSE_POSITIVE');
  const [rat, setRat] = useState('Benign disposable test fixture');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setRows((await apiFetch('/api/v3/endpoint-protection/reviews'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load review history.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const submit = async () => {
    setErr(''); setMsg('');
    try {
      await apiFetch('/api/v3/endpoint-protection/reviews/transition', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ finding_id: fid, state: st, operator: 'human_reviewer', rationale: rat }) });
      setMsg(`Updated ${fid} -> ${st} (AV exclusions untouched)`);
      await load();
    } catch (x) { setErr(x?.message || 'Review transition failed.'); }
  };
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">False-Positive Management (10-State Workflow)</h1>
        <p className="text-xs text-slate-500">Time-limited suppression &amp; rationale tracking; NEVER modifies real antivirus exclusions</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <input aria-label="Finding ID" value={fid} onChange={(e) => setFid(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5" />
        <select aria-label="Review state" value={st} onChange={(e) => setSt(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option>NEW</option><option>UNDER_REVIEW</option><option>CONFIRMED</option><option>FALSE_POSITIVE</option><option>BENIGN_EXPECTED</option><option>DUPLICATE</option><option>INSUFFICIENT_EVIDENCE</option><option>SUPPRESSED</option><option>RESOLVED</option><option>CLOSED</option>
        </select>
        <input aria-label="Rationale" value={rat} onChange={(e) => setRat(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 w-64" />
        <button onClick={submit} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Record Review</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Finding</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Operator</th><th className="py-1 pr-2">Rationale</th><th className="py-1 pr-2">AV Mod</th></tr></thead>
          <tbody>{rows.map((r) => (<tr key={r.finding_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{r.finding_id}</td><td className="py-1.5 pr-2 font-mono">{r.state}</td><td className="py-1.5 pr-2 font-mono">{r.operator}</td><td className="py-1.5 pr-2">{r.rationale}</td><td className="py-1.5 pr-2 font-mono">{String(r.modifies_av_exclusions)}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
