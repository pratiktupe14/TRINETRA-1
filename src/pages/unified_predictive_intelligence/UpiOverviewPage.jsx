import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function UpiOverviewPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setOv(await apiFetch('/api/v3/predictive-intelligence/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load Unified Predictive Intelligence overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Predictive Intelligence Centre</h1><p className="text-xs text-slate-500">Phase {ov?.phase || '9.9G'} • Schema {ov?.schema_version || 'upi-v3.9g'} • SAFE_MODE=True • Production promotion disabled</p></div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-emerald-800 text-xs font-mono font-semibold">DB: {ov?.db_integrity || '—'}</span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Registered Models</div><div className="text-2xl font-semibold mt-1">{ov?.models_registered ?? 0}</div><div className="text-xs text-slate-500 mt-1">P9.7.1 + P9.9D + P9.9F</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Decision Packets</div><div className="text-2xl font-semibold mt-1">{ov?.decision_packets_count ?? 0}</div><div className="text-xs text-slate-500 mt-1">Shift &amp; expiry abstention</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Guardian Gate</div><div className="text-lg font-semibold font-mono mt-1 text-emerald-700">MANDATORY</div><div className="text-xs text-slate-500 mt-1">host_exec=false</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Deployment Class</div><div className="text-lg font-semibold font-mono mt-1 text-amber-700">RESEARCH_ONLY</div><div className="text-xs text-slate-500 mt-1">auto_retrain=false</div></div>
      </div>
    </div>
  );
}
