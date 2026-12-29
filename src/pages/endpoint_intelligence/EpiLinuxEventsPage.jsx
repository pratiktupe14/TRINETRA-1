import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiLinuxEventsPage({ refreshSignal }) {
  const [source, setSource] = useState('loghub_openssh');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch(`/api/v3/endpoint-intelligence/events/linux?source=${source}&limit=15`)); }
    catch (e) { setError(e?.message || 'Failed to load Linux events.'); }
  }, [source]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Linux Event Intelligence</h1><p className="text-xs text-slate-500">Offline LogHub adapters on Windows host • Redacted fields &amp; explicit missing_fields</p></div>
        <select value={source} onChange={(e) => setSource(e.target.value)} className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs">
          <option value="loghub_openssh">LogHub OpenSSH</option><option value="loghub_linux">LogHub Linux</option>
        </select>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="text-xs text-slate-600">Status: <span className="font-mono font-semibold">{data?.status || '-'}</span> • Live Linux available: {String(data?.live_linux_available ?? false)}</div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200"><tr><th className="p-3">Event ID</th><th className="p-3">Timestamp</th><th className="p-3">Host / Service</th><th className="p-3">Message (Redacted)</th><th className="p-3">Missing</th></tr></thead>
          <tbody className="divide-y divide-slate-100">
            {(data?.events || []).map((e) => (
              <tr key={e.event_id}><td className="p-3 font-mono">{e.event_id}</td><td className="p-3 font-mono text-[10px]">{e.timestamp}</td><td className="p-3">{e.host} / {e.service}</td><td className="p-3 max-w-md truncate">{e.fields?.Message}</td><td className="p-3 text-[10px] text-slate-500">{(e.missing_fields || []).join(', ')}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
