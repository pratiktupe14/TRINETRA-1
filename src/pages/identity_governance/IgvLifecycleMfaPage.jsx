import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function IgvLifecycleMfaPage({ refreshSignal }) {
  const [rows, setRows] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setRows((await apiFetch('/api/v3/identity-governance/identities'))?.items || []); }
    catch (x) { setErr(x?.message || 'Failed to load identities.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Identity Lifecycle, MFA Posture &amp; Privileged Accounts</h1>
        <p className="text-xs text-slate-500">Namespace-scoped pseudonyms only; REGISTERED MFA never implies ENFORCED; zero credentials stored</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        {rows.length === 0 ? (
          <div className="text-xs text-slate-500">No synthetic identities imported yet. Use Providers &amp; Safe Synthetic Import first.</div>
        ) : (
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Identity Ref</th><th className="py-1 pr-2">Namespace</th><th className="py-1 pr-2">Type</th><th className="py-1 pr-2">Lifecycle</th><th className="py-1 pr-2">MFA State</th><th className="py-1 pr-2">Enforced</th><th className="py-1 pr-2">Priv</th></tr></thead>
            <tbody>{rows.map((r) => (<tr key={r.identity_ref} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-semibold">{r.identity_ref}</td><td className="py-1.5 pr-2 font-mono">{r.tenant_namespace}</td><td className="py-1.5 pr-2 font-mono">{r.identity_type}</td><td className="py-1.5 pr-2 font-mono">{r.lifecycle_state}</td><td className="py-1.5 pr-2 font-mono">{r.mfa_state}</td><td className="py-1.5 pr-2 font-mono">{String(r.mfa_enforced)}</td><td className="py-1.5 pr-2 font-mono">{String(r.is_privileged)}</td></tr>))}</tbody>
          </table>
        )}
      </div>
    </div>
  );
}
