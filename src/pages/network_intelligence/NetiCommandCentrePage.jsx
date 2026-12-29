import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiCommandCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setOv(await apiFetch('/api/v3/network-intelligence/overview')); }
    catch (e) { setError(e?.message || 'Failed to load network intelligence overview.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);
  const c = ov?.counts || {};
  const exp = ov?.export_formats?.export || {};

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Network Intelligence Command Centre</h1>
          <p className="text-xs text-slate-500">Phase 9.5 • SAFE_MODE=True • Passive metadata-only • Legacy World Model untouched</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-slate-200 bg-slate-100 text-slate-700 text-xs font-semibold">
          {ov?.live_monitoring_default || 'COLLECTION_DISABLED'}
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Audited Sources</div><div className="text-2xl font-semibold mt-1">{c.net_sources ?? 0}</div><div className="text-xs text-slate-500 mt-1">LANL, CTU-13 S1, IoT subsets</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Flow Windows</div><div className="text-2xl font-semibold mt-1">{c.net_flow_windows ?? 0}</div><div className="text-xs text-slate-500 mt-1">10s / 60s / 300s / 900s / 3600s</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Observed Devices</div><div className="text-2xl font-semibold mt-1">{c.net_devices ?? 0}</div><div className="text-xs text-slate-500 mt-1">{c.net_topology_edges ?? 0} topology edges</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] uppercase text-slate-500">Active Auths</div><div className="text-2xl font-semibold mt-1">{ov?.active_authorizations ?? 0}</div><div className="text-xs text-slate-500 mt-1">Host enforcement: disabled</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="text-xs font-semibold uppercase text-slate-600 mb-2">Universal Export Capabilities</div>
        <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-5 gap-2 text-xs">
          {Object.entries(exp).map(([k, v]) => (
            <div key={k} className="p-2 rounded border border-slate-100 flex flex-wrap justify-between items-center gap-1.5 min-w-0">
              <span className="font-mono uppercase text-slate-800">{k}</span>
              <span className={`px-1.5 py-0.5 rounded text-[10px] font-mono whitespace-nowrap ${v === 'AVAILABLE' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>{v}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
