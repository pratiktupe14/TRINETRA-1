import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiTelemetryGovernancePage({ refreshSignal }) {
  const [auths, setAuths] = useState([]);
  const [privacy, setPrivacy] = useState(null);
  const [audit, setAudit] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [a, p, au] = await Promise.all([
        apiFetch('/api/v3/endpoint-intelligence/authorizations'),
        apiFetch('/api/v3/endpoint-intelligence/privacy'),
        apiFetch('/api/v3/endpoint-intelligence/audit'),
      ]);
      setAuths(a?.items || []); setPrivacy(p); setAudit(au?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load governance status.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Telemetry Governance &amp; Audit</h1><p className="text-xs text-slate-500">Explicit opt-in authorizations, retention policy &amp; append-only audit history</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 text-xs">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="font-semibold uppercase text-slate-600 text-[11px]">Authorizations ({auths.length})</div>
          {auths.map((a) => <div key={a.authorization_id} className="p-2 rounded border border-slate-100"><div className="flex justify-between"><span className="font-mono font-semibold">{a.authorization_id}</span><span className="px-2 py-0.5 rounded-full bg-slate-100 font-mono text-[10px]">{a.state}</span></div><div className="text-slate-600">{a.purpose}</div><div className="text-[10px] text-slate-400">Expires: {a.expires_at}</div></div>)}
          {auths.length === 0 && <div className="text-slate-400">No authorizations created (COLLECTION_DISABLED).</div>}
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="font-semibold uppercase text-slate-600 text-[11px]">Privacy &amp; Retention Policy</div>
          <pre className="bg-slate-50 border border-slate-200 rounded p-2 text-[11px] font-mono overflow-x-auto">{JSON.stringify(privacy, null, 2)}</pre>
        </div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-1.5">
        <div className="font-semibold uppercase text-slate-600 text-[11px]">Audit Log ({audit.length})</div>
        {audit.map((x) => <div key={x.audit_id} className="p-1.5 border-b border-slate-100 flex justify-between gap-2"><span><strong>{x.action_type}</strong> — {x.summary}</span><span className="text-[10px] font-mono text-slate-400">{x.created_at}</span></div>)}
      </div>
    </div>
  );
}
