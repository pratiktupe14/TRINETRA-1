import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BdrRestoreLifecyclePage({ refreshSignal }) {
  const [reqs, setReqs] = useState([]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setReqs((await apiFetch('/api/v3/backup-recovery/restore-requests'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load restore requests.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const act = async (action, requestId) => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch(`/api/v3/backup-recovery/restore/${action}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ request_id: requestId, operator: 'human_reviewer' }) });
      setMsg(`${requestId} -> ${r?.state}`);
      await load();
    } catch (x) { setErr(x?.message || `Action ${action} failed.`); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Guardian Approval, Restore Execution &amp; Rollback</h1>
        <p className="text-xs text-slate-500">Isolated destination restores only; plan_hash bound; anti-self-approval enforced; independent post-restore checks</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        {reqs.length === 0 ? (
          <div className="text-xs text-slate-500">No restore requests yet. Request one from the Backup Operations workspace.</div>
        ) : (
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Request ID</th><th className="py-1 pr-2">Backup ID</th><th className="py-1 pr-2">State</th><th className="py-1 pr-2">Approval</th><th className="py-1 pr-2">Verify</th><th className="py-1 pr-2">Actions</th></tr></thead>
            <tbody>{reqs.map((r) => (
              <tr key={r.request_id} className="border-b border-slate-100">
                <td className="py-1.5 pr-2 font-mono font-semibold">{r.request_id}</td>
                <td className="py-1.5 pr-2 font-mono">{r.backup_id}</td>
                <td className="py-1.5 pr-2 font-mono">{r.state}</td>
                <td className="py-1.5 pr-2 font-mono">{r.approval_state}</td>
                <td className="py-1.5 pr-2 font-mono">{r.verification_status || '-'}</td>
                <td className="py-1.5 pr-2 flex flex-wrap gap-1">
                  <button onClick={() => act('approve', r.request_id)} className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[11px]">Approve</button>
                  <button onClick={() => act('reject', r.request_id)} className="px-2 py-0.5 rounded bg-rose-600 text-white text-[11px]">Reject</button>
                  <button onClick={() => act('execute', r.request_id)} className="px-2 py-0.5 rounded bg-blue-600 text-white text-[11px]">Restore</button>
                  <button onClick={() => act('rollback', r.request_id)} className="px-2 py-0.5 rounded bg-amber-600 text-white text-[11px]">Rollback</button>
                </td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </div>
  );
}
