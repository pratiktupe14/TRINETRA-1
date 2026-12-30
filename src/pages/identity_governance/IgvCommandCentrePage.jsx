import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function IgvCommandCentrePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setData(await apiFetch('/api/v3/identity-governance/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load identity governance overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const m = data?.metrics || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Enterprise Identity Protection &amp; Governance</h1>
        <p className="text-xs text-slate-500">Phase 9.16 · Zero real passwords/tokens, ACCOUNT_MUTATION_ENABLED=false, Zero Trust sim &amp; access certification</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ['IG01–IG60 Passed', `${m.passed ?? '-'} / ${m.total_scenarios ?? 60}`],
          ['Real Passwords', String(m.real_passwords_collected ?? 0)],
          ['Real Tokens', String(m.real_tokens_collected ?? 0)],
          ['Account Modifications', String(m.real_account_modifications ?? 0)],
          ['Password Resets', String(m.real_password_resets ?? 0)],
          ['Sessions Revoked', String(m.real_sessions_revoked ?? 0)],
          ['Live Dir Connects', String(m.unauthorized_directory_connections ?? 0)],
          ['SQLite Integrity', data?.db_integrity || '-'],
        ].map(([k, v]) => (
          <div key={k} className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm">
            <div className="text-[11px] text-slate-500">{k}</div>
            <div className="text-lg font-semibold font-mono text-slate-900 mt-0.5">{v}</div>
          </div>
        ))}
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs font-mono text-slate-700">
        SAFE_MODE=true · HOST_DISABLED=true · ACCOUNT_MUTATION_ENABLED=false · LIVE_DIRECTORY_CONNECT_ENABLED=false · RESEARCH_ONLY
      </div>
    </div>
  );
}
