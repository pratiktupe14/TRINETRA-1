import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiWindowsEventsPage({ refreshSignal }) {
  const [channel, setChannel] = useState('Application');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch(`/api/v3/endpoint-intelligence/events/windows?channel=${channel}`)); }
    catch (e) { setError(e?.message || 'Failed to inspect Windows event adapter.'); }
  }, [channel]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div><h1 className="text-lg font-semibold text-slate-900">Windows Event Intelligence</h1><p className="text-xs text-slate-500">Bounded read-only adapter • No auto-elevation, no Sysmon install, no raw secret messages</p></div>
        <select value={channel} onChange={(e) => setChannel(e.target.value)} className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs">
          <option value="Application">Application</option><option value="System">System</option><option value="Security">Security</option>
        </select>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {data && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
          <div className="flex items-center gap-2"><span className="font-semibold">Adapter Status:</span><span className="px-2 py-0.5 rounded-full bg-amber-50 border border-amber-200 text-amber-800 font-mono text-[10px]">{data.status}</span></div>
          <div className="text-slate-600">{data.note || 'Ready.'}</div>
          <div className="text-slate-500">Channel: <span className="font-mono">{data.channel}</span> • Events returned: {(data.events || []).length}</div>
        </div>
      )}
    </div>
  );
}
