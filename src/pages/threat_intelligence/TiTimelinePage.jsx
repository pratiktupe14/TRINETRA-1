import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function TiTimelinePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/threat-intelligence/timeline?limit=40')); }
    catch (e) { setError(e?.message || 'Failed to load intelligence timeline.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Intelligence Timeline</h1>
        <p className="text-xs text-slate-500">{data?.note || 'Read-only source event timestamps distinct from ingestion time'}</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs">
          <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Source Event Time</th><th className="py-2 px-3">Type</th><th className="py-2 px-3">Source</th><th className="py-2 px-3">Identifier</th><th className="py-2 px-3">Summary</th></tr></thead>
          <tbody>
            {(data?.events || []).map((ev, i) => (
              <tr key={i} className="border-b border-slate-100 last:border-0">
                <td className="py-2 px-3 whitespace-nowrap text-slate-600">{ev.source_event_time}</td>
                <td className="py-2 px-3 font-mono text-[10px]">{ev.event_type}</td>
                <td className="py-2 px-3 text-slate-600">{ev.source}</td>
                <td className="py-2 px-3 font-mono font-semibold">{ev.identifier}</td>
                <td className="py-2 px-3 text-slate-700 max-w-md truncate">{ev.summary}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
