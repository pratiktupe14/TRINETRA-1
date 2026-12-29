import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function IdiCommandCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try { setOv(await apiFetch('/api/v3/identity-intelligence/overview')); }
    catch (e) { setError(e?.message || 'Failed to load identity overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const c = ov?.counts || {};
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Identity Intelligence Command Centre</h1>
          <p className="text-xs text-slate-500">Phase 9.6 • SAFE_MODE=True • Zero credential storage • Account mutation disabled</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-slate-200 bg-slate-100 text-slate-700 text-xs font-semibold">{ov?.collection_default || 'COLLECTION_DISABLED'}</span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Audited Sources</div><div className="text-2xl font-semibold mt-1">{c.id_sources ?? 0}</div><div className="text-xs text-slate-500 mt-1">LANL + LogHub 2k</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Observed Identities</div><div className="text-2xl font-semibold mt-1">{c.id_identities ?? 0}</div><div className="text-xs text-slate-500 mt-1">Namespace-scoped</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Auth Windows</div><div className="text-2xl font-semibold mt-1">{c.id_auth_windows ?? 0}</div><div className="text-xs text-slate-500 mt-1">{c.id_relationships ?? 0} graph edges</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Directory Adapter</div><div className="text-lg font-semibold mt-2 font-mono">{ov?.directory_integration || 'EXPORT_ONLY'}</div><div className="text-xs text-slate-500 mt-1">Live AD disconnected</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
        <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">Account Mutation</div><div className="font-mono font-semibold text-emerald-700 mt-0.5">DISABLED</div></div>
        <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">Guardian Gate</div><div className="font-mono font-semibold text-emerald-700 mt-0.5">REQUIRED</div></div>
        <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">Active Auths</div><div className="font-mono font-semibold mt-0.5">{ov?.active_authorizations ?? 0}</div></div>
        <div className="p-2 rounded bg-slate-50 border border-slate-100"><div className="text-[10px] uppercase text-slate-500">Twin Snapshots</div><div className="font-mono font-semibold mt-0.5">{c.id_twin_snapshots ?? 0}</div></div>
      </div>
    </div>
  );
}
