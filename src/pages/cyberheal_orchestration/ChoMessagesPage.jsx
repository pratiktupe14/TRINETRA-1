import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ChoMessagesPage({ refreshSignal }) {
  const [msgs, setMsgs] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setMsgs((await apiFetch('/api/v3/cyberheal-orchestration/messages'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load agent communication messages.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Agent Communication Bus</h1><p className="text-xs text-slate-500">Typed messages with TTL, idempotency deduplication, bounded queues &amp; circular loop guards (showing {msgs.length})</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Workflow</th><th className="py-1.5 pr-2">Type</th><th className="py-1.5 pr-2">Sender → Recipient</th><th className="py-1.5 pr-2">Auth Context</th></tr></thead>
          <tbody>{msgs.slice(0, 80).map((m) => (<tr key={m.message_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono">{m.workflow_id}</td><td className="py-1.5 pr-2 font-mono font-medium">{m.message_type}</td><td className="py-1.5 pr-2 font-mono">{m.sender_agent} → {m.recipient_agent}</td><td className="py-1.5 pr-2 font-mono text-slate-500">{m.authorization_context}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
