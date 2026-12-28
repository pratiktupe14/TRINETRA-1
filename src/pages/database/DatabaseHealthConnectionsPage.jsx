import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DatabaseHealthConnectionsPage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/storage/connections')); } catch (e) { setError(e?.message || 'Error'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Database Health &amp; Connections</h1>
          <p className="text-xs text-slate-500">Pool sizing, latency &amp; connection status (credentials redacted)</p>
        </div>
        <button type="button" onClick={load} className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-xs font-medium hover:bg-slate-50">Refresh</button>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">PostgreSQL</div>
          <div className="text-sm font-semibold mt-1">{data?.postgresql?.status || '—'}</div>
          <div className="text-xs text-slate-500 mt-1">{data?.postgresql?.detail || '—'}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Offline V3 SQLite</div>
          <div className="text-sm font-semibold mt-1">{data?.offline_sqlite?.status || '—'}</div>
          <div className="text-xs text-slate-500 mt-1">Pending sync: {data?.offline_sqlite?.pending_sync ?? 0}</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-[11px] text-slate-500 uppercase">Pool Settings</div>
          <div className="text-sm font-semibold mt-1">Size {data?.pool_config?.pool_size ?? '—'} (+{data?.pool_config?.max_overflow ?? '—'})</div>
          <div className="text-xs text-slate-500 mt-1">Timeout: {data?.pool_config?.connect_timeout_s ?? '—'}s</div>
        </div>
      </div>
    </div>
  );
}
