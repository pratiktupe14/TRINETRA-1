import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ArAppsRuntimesPage({ refreshSignal }) {
  const [apps, setApps] = useState([]);
  const [rts, setRts] = useState([]);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try {
      const [a, r] = await Promise.all([apiFetch('/api/v3/application-recovery/applications'), apiFetch('/api/v3/application-recovery/runtimes')]);
      setApps(a?.items || []); setRts(r?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load registry & runtimes.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Application Registry &amp; Runtime Compatibility</h1><p className="text-xs text-slate-500">15 registered contracts • Honest live host runtime probe • Host OS services strictly disabled</p></div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <div className="text-xs font-semibold text-slate-700 mb-2">Live Runtime Compatibility ({rts.length})</div>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">Runtime</th><th className="py-1.5 pr-2">Status</th><th className="py-1.5 pr-2">Mode</th></tr></thead>
            <tbody>{rts.map((r) => (<tr key={r.runtime} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{r.runtime}</td><td className="py-1.5 pr-2 font-mono">{r.status}</td><td className="py-1.5 pr-2 font-mono text-slate-500">{r.mode}</td></tr>))}</tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
          <div className="text-xs font-semibold text-slate-700 mb-2">Registered Applications ({apps.length})</div>
          <table className="w-full text-xs text-left border-collapse">
            <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1.5 pr-2">App ID</th><th className="py-1.5 pr-2">Type</th><th className="py-1.5 pr-2">Auth Status</th></tr></thead>
            <tbody>{apps.map((a) => (<tr key={a.application_id} className="border-b border-slate-100"><td className="py-1.5 pr-2 font-mono font-medium">{a.application_id}</td><td className="py-1.5 pr-2 font-mono">{a.application_type}</td><td className="py-1.5 pr-2 font-mono">{a.authorization_status}</td></tr>))}</tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
