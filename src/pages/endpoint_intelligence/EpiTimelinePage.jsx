import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiTimelinePage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [recs, setRecs] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [t, r] = await Promise.all([
        apiFetch('/api/v3/endpoint-intelligence/timeline'),
        apiFetch('/api/v3/endpoint-intelligence/cyberheal-recommendations'),
      ]);
      setItems(t?.items || []); setRecs(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load timeline.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Endpoint Investigation Timeline</h1><p className="text-xs text-slate-500">Chronological events, anomalies &amp; Guardian-isolated CyberHeal advisory recommendations</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
          <div className="font-semibold uppercase text-slate-600 text-[11px]">Timeline ({items.length})</div>
          {items.map((it, i) => <div key={i} className="p-2 rounded border border-slate-100 flex justify-between gap-2"><div><span className="font-mono text-[10px] text-slate-500">{it.timestamp}</span> • <strong>{it.kind}</strong> ({it.source}) — {it.summary}</div><span className="font-mono text-[10px] text-slate-400">{it.ref}</span></div>)}
          {items.length === 0 && <div className="text-slate-400">No timeline entries yet.</div>}
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
          <div className="font-semibold uppercase text-slate-600 text-[11px]">CyberHeal Advisory ({recs.length})</div>
          {recs.map((r) => <div key={r.packet_id} className="p-2 rounded border border-amber-100 bg-amber-50/40"><div className="font-semibold">{r.finding_type}</div><div className="text-slate-600">{r.problem_description}</div><div className="text-[10px] font-mono text-amber-800 mt-1">remediation_authorized=false</div></div>)}
          {recs.length === 0 && <div className="text-slate-400">No advisory packets pending.</div>}
        </div>
      </div>
    </div>
  );
}
