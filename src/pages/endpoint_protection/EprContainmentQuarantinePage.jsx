import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EprContainmentQuarantinePage({ refreshSignal }) {
  const [props, setProps] = useState([]);
  const [quar, setQuar] = useState([]);
  const [fixId, setFixId] = useState('fix_benign_01');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [p, q] = await Promise.all([apiFetch('/api/v3/endpoint-protection/proposals'), apiFetch('/api/v3/endpoint-protection/quarantine')]);
      setProps(p?.items || []); setQuar(q?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load containment proposals.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const create = async () => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/endpoint-protection/proposals/create', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ target_fixture_id: fixId, proposal_type: 'FIXTURE_QUARANTINE' }) });
      setMsg(`Created proposal ${r?.proposal_id} (awaiting Guardian review)`);
      await load();
    } catch (x) { setErr(x?.message || 'Failed to create proposal.'); }
  };

  const act = async (action, proposalId) => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch(`/api/v3/endpoint-protection/proposals/${action}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ proposal_id: proposalId, operator: 'human_reviewer' }) });
      setMsg(`${proposalId} -> ${r?.state}`);
      await load();
    } catch (x) { setErr(x?.message || `Action ${action} failed.`); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Containment Planner &amp; Reversible Fixture Quarantine</h1>
        <p className="text-xs text-slate-500">Project-generated benign fixtures only; checksum preserved; zero user files touched; HOST_DISABLED enforced</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <input aria-label="Fixture identifier" value={fixId} onChange={(e) => setFixId(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5" />
        <button onClick={create} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Create Containment Proposal</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Proposals ({props.length})</h2>
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Proposal</th><th className="py-1 pr-2">Fixture</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Approval</th><th className="py-1 pr-2">Actions</th></tr></thead>
          <tbody>{props.map((p) => (
            <tr key={p.proposal_id} className="border-b border-slate-100">
              <td className="py-1.5 pr-2 font-mono font-semibold">{p.proposal_id}</td>
              <td className="py-1.5 pr-2 font-mono">{p.target_fixture_id}</td>
              <td className="py-1.5 pr-2 font-mono">{p.state}</td>
              <td className="py-1.5 pr-2 font-mono">{p.approval_state}</td>
              <td className="py-1.5 pr-2 flex flex-wrap gap-1">
                <button onClick={() => act('approve', p.proposal_id)} className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[11px]">Approve</button>
                <button onClick={() => act('reject', p.proposal_id)} className="px-2 py-0.5 rounded bg-rose-600 text-white text-[11px]">Reject</button>
                <button onClick={() => act('quarantine', p.proposal_id)} className="px-2 py-0.5 rounded bg-blue-600 text-white text-[11px]">Quarantine Fixture</button>
                <button onClick={() => act('restore', p.proposal_id)} className="px-2 py-0.5 rounded bg-amber-600 text-white text-[11px]">Restore</button>
              </td>
            </tr>
          ))}</tbody>
        </table>
      </div>
      {quar.length > 0 && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <h2 className="text-xs font-semibold text-slate-700 mb-2 uppercase">Quarantine Vault ({quar.length})</h2>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">ID</th><th className="py-1 pr-2">Fixture Rel</th><th className="py-1 pr-2">SHA-256</th><th className="py-1 pr-2">Status</th></tr></thead>
            <tbody>{quar.map((q) => (<tr key={q.quarantine_id} className="border-b border-slate-100"><td className="py-1 pr-2 font-mono">{q.quarantine_id}</td><td className="py-1 pr-2 font-mono">{q.original_rel}</td><td className="py-1 pr-2 font-mono text-[11px]">{q.sha256?.slice(0, 16)}</td><td className="py-1 pr-2 font-mono">{q.status}</td></tr>))}</tbody>
          </table>
        </div>
      )}
    </div>
  );
}
