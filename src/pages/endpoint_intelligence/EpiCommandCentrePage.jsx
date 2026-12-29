import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiCommandCentrePage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [caps, setCaps] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [o, c] = await Promise.all([
        apiFetch('/api/v3/endpoint-intelligence/overview'),
        apiFetch('/api/v3/endpoint-intelligence/capabilities'),
      ]);
      setOv(o); setCaps(c);
    } catch (e) { setError(e?.message || 'Failed to load endpoint command centre.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const lr = ov?.latest_resource;
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Endpoint Command Centre</h1>
          <p className="text-xs text-slate-500">Pseudonymous endpoint <span className="font-mono">{ov?.endpoint_ref || '-'}</span> • SAFE_MODE=True • HOST_DISABLED • Live collection off by default</p>
        </div>
        <span className={`px-2.5 py-1 rounded-full border text-xs font-semibold ${ov?.collection_status === 'ACTIVE_AUTHORIZED' ? 'border-emerald-200 bg-emerald-50 text-emerald-700' : 'border-slate-200 bg-slate-100 text-slate-700'}`}>
          {ov?.collection_status || 'COLLECTION_DISABLED'}
        </span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">CPU / RAM</div><div className="text-2xl font-semibold mt-1">{lr ? `${lr.cpu_percent}% / ${lr.ram_used_percent}%` : 'N/A'}</div><div className="text-xs text-slate-500 mt-1">{lr ? `${lr.ram_available_gb} GB free` : 'No authorized sample'}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Active Authorizations</div><div className="text-2xl font-semibold mt-1">{ov?.active_authorizations_count ?? 0}</div><div className="text-xs text-slate-500 mt-1">Default COLLECTION_DISABLED</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Open Anomalies</div><div className="text-2xl font-semibold mt-1">{ov?.open_anomalies ?? 0}</div><div className="text-xs text-slate-500 mt-1">Causal baseline deviations</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Collectors Ready</div><div className="text-2xl font-semibold mt-1">{Object.values(caps?.collectors || {}).filter((c) => c.status === 'AVAILABLE').length} / {Object.keys(caps?.collectors || {}).length}</div><div className="text-xs text-slate-500 mt-1">{caps?.os_family || '-'} {caps?.os_release || ''}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="text-xs font-semibold uppercase text-slate-600 mb-2">Collector Capability Summary</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
          {Object.entries(caps?.collectors || {}).map(([k, v]) => (
            <div key={k} className="p-2 rounded border border-slate-100 flex justify-between items-center gap-2">
              <span className="font-mono text-slate-800">{k}</span>
              <span className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${v.status === 'AVAILABLE' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>{v.status}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
