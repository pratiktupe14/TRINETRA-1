import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function LabAuditExportsPage({ refreshSignal }) {
  const [audit, setAudit] = useState([]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try { setAudit((await apiFetch('/api/v3/validation-lab/audit')).items || []); }
    catch (x) { setErr(x?.message || 'Failed to load lab audit.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const testBlock = async (ep) => {
    setMsg('');
    try {
      await apiFetch(ep, { method: 'POST' });
      setMsg(`Unexpected allow on ${ep}`);
    } catch (x) {
      setMsg(`Correctly blocked (${ep}): ${x?.message || 'HTTP 403'}`);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Laboratory Audit, Safety Blocks &amp; Exports</h1>
          <p className="text-xs text-slate-500">Redacted exports at /api/v3/validation-lab/export/&lt;fmt&gt; · Host &amp; Guest execution blocked (HTTP 403)</p>
        </div>
        <div className="flex gap-2">
          <button onClick={() => testBlock('/api/v3/validation-lab/execute-guest')} className="text-xs px-2.5 py-1.5 rounded bg-amber-600 text-white">Test Guest Block</button>
          <button onClick={() => testBlock('/api/v3/validation-lab/execute-host')} className="text-xs px-2.5 py-1.5 rounded bg-red-600 text-white">Test Host Block</button>
        </div>
      </div>
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-800">{msg}</div>}
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm font-mono text-[11px] space-y-1 max-h-96 overflow-y-auto">
        {audit.map((a) => (<div key={a.audit_id} className="border-b border-slate-100 py-1">{a.created_at} · <strong>{a.action_type}</strong> · {a.actor} · {a.summary}</div>))}
      </div>
    </div>
  );
}
