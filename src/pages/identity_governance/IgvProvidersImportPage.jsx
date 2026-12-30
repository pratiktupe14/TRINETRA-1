import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function IgvProvidersImportPage({ refreshSignal }) {
  const [provs, setProvs] = useState([]);
  const [ns, setNs] = useState('tenant_syn_alpha');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setProvs((await apiFetch('/api/v3/identity-governance/providers'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load identity providers.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const doImport = async () => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/identity-governance/import-synthetic', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ tenant_namespace: ns }) });
      setMsg(`Imported ${r?.records?.length || 0} pseudonymized identities; stripped fields: ${(r?.credential_fields_stripped || []).join(', ') || 'none'}`);
    } catch (x) { setErr(x?.message || 'Import failed.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Identity Providers &amp; Safe Synthetic Import</h1>
        <p className="text-xs text-slate-500">Live AD/Entra/LDAP connections strictly disabled; credential fields stripped automatically</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2 items-center">
        <input aria-label="Tenant namespace" value={ns} onChange={(e) => setNs(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5" />
        <button onClick={doImport} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Import Synthetic Fixture</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Provider</th><th className="py-1 pr-2">Connector</th><th className="py-1 pr-2">Config</th><th className="py-1 pr-2">Live</th><th className="py-1 pr-2">Reason</th></tr></thead>
          <tbody>{provs.map((p) => (<tr key={p.provider_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-semibold">{p.name}</td><td className="py-1.5 pr-2 font-mono">{p.connector_status}</td><td className="py-1.5 pr-2 font-mono">{p.configuration_state}</td><td className="py-1.5 pr-2 font-mono">{String(p.live_connection_enabled)}</td><td className="py-1.5 pr-2 text-slate-600">{p.reason}</td></tr>))}</tbody>
        </table>
      </div>
    </div>
  );
}
