import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function IgvCertificationsPage({ refreshSignal }) {
  const [ids, setIds] = useState([]);
  const [camps, setCamps] = useState([]);
  const [target, setTarget] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [i, c] = await Promise.all([apiFetch('/api/v3/identity-governance/identities'), apiFetch('/api/v3/identity-governance/campaigns')]);
      const ii = i?.items || [];
      setIds(ii);
      if (!target && ii.length > 0) setTarget(ii[0].identity_ref);
      setCamps(c?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load certification campaigns.'); }
  }, [target]);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const create = async () => {
    const tid = target || 'id_fixture_demo';
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/identity-governance/campaigns/create', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tenant_namespace: 'tenant_syn_alpha', title: 'Quarterly Fixture Review', reviewer_ref: 'mgr_01', target_identity_ref: tid }) });
      setMsg(`Created campaign ${r?.campaign_id}`);
      await load();
    } catch (x) { setErr(x?.message || 'Campaign creation failed.'); }
  };

  const decide = async (cid, decision) => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/identity-governance/campaigns/decide', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ campaign_id: cid, decision, operator: 'mgr_01', rationale: `Operator ${decision}` }) });
      setMsg(`${cid} -> ${r?.decision} (no live account change)`);
      await load();
    } catch (x) { setErr(x?.message || 'Decision failed.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Access Certification Campaigns</h1>
        <p className="text-xs text-slate-500">Anti-self-approval enforced; decisions NEVER trigger live enterprise account mutations</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <select aria-label="Target identity" value={target} onChange={(e) => setTarget(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          {ids.length === 0 && <option value="id_fixture_demo">id_fixture_demo</option>}
          {ids.map((x) => (<option key={x.identity_ref} value={x.identity_ref}>{x.identity_ref}</option>))}
        </select>
        <button onClick={create} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Create Access Review</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Campaign</th><th className="py-1 pr-2">Target</th><th className="py-1 pr-2">Decision</th><th className="py-1 pr-2">Actions</th></tr></thead>
          <tbody>{camps.map((c) => (
            <tr key={c.campaign_id} className="border-b border-slate-100">
              <td className="py-1.5 pr-2 font-mono font-semibold">{c.campaign_id}</td>
              <td className="py-1.5 pr-2 font-mono">{c.target_identity_ref}</td>
              <td className="py-1.5 pr-2 font-mono">{c.decision}</td>
              <td className="py-1.5 pr-2 flex gap-1">
                <button onClick={() => decide(c.campaign_id, 'APPROVED')} className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[11px]">Approve</button>
                <button onClick={() => decide(c.campaign_id, 'REJECTED')} className="px-2 py-0.5 rounded bg-rose-600 text-white text-[11px]">Reject</button>
                <button onClick={() => decide(c.campaign_id, 'ESCALATED')} className="px-2 py-0.5 rounded bg-amber-600 text-white text-[11px]">Escalate</button>
              </td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}
