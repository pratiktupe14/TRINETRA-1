import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeAlertsPage({ refreshSignal }) {
  const [data, setData] = useState({ items: [], total: 0, counts_by_state: {} });
  const [stateFilter, setStateFilter] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const q = new URLSearchParams({ limit: '50' });
      if (stateFilter) q.set('state', stateFilter);
      setData(await apiFetch(`/api/v3/detection/alerts?${q.toString()}`));
    } catch (e) { setError(e?.message || 'Failed to load alerts.'); }
  }, [stateFilter]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const triage = async (alertId, target) => {
    setError('');
    try {
      await apiFetch(`/api/v3/detection/alerts/${alertId}/transition`, {
        method: 'POST',
        body: JSON.stringify({ target_state: target, actor: 'operator', rationale: `Operator moved alert to ${target} from queue.` }),
      });
      await load();
    } catch (e) { setError(e?.message || 'Transition requires local operator token.'); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Detection Alerts Queue</h1>
          <p className="text-xs text-slate-500">Deduplicated offline replay alerts ({data.total} total) • Append-only lifecycle transitions</p>
        </div>
        <select value={stateFilter} onChange={(e) => setStateFilter(e.target.value)} className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs">
          <option value="">All States</option>
          {['NEW', 'TRIAGED', 'UNDER_REVIEW', 'ACKNOWLEDGED', 'CONFIRMED_BY_REVIEW', 'FALSE_POSITIVE', 'BENIGN_EXPECTED', 'DUPLICATE', 'SUPPRESSED', 'RESOLVED', 'CLOSED'].map((s) => (
            <option key={s} value={s}>{s} ({data.counts_by_state?.[s] ?? 0})</option>
          ))}
        </select>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr><th className="p-3">Rule / Scenario</th><th className="p-3">Host</th><th className="p-3">Severity</th><th className="p-3">State</th><th className="p-3">Hits</th><th className="p-3">Action</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {(data.items || []).map((a) => (
              <tr key={a.alert_id} className="hover:bg-slate-50">
                <td className="p-3"><div className="font-medium text-slate-900">{a.rule_title}</div><div className="text-[10px] text-slate-400 font-mono">{a.alert_id} • {a.scenario_id}</div></td>
                <td className="p-3 font-mono">{a.host}</td>
                <td className="p-3 font-semibold">{a.severity}</td>
                <td className="p-3"><span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 text-[10px] font-mono">{a.state}</span></td>
                <td className="p-3">{a.hit_count}</td>
                <td className="p-3 flex flex-wrap gap-1">
                  {a.state === 'NEW' && <button onClick={() => triage(a.alert_id, 'TRIAGED')} className="px-2 py-1 rounded bg-slate-900 text-white text-[10px]">Triage</button>}
                  {(a.state === 'NEW' || a.state === 'TRIAGED') && <button onClick={() => triage(a.alert_id, 'UNDER_REVIEW')} className="px-2 py-1 rounded border border-amber-300 bg-amber-50 text-amber-800 text-[10px]">Review</button>}
                  {(a.state === 'TRIAGED' || a.state === 'UNDER_REVIEW') && <button onClick={() => triage(a.alert_id, 'FALSE_POSITIVE')} className="px-2 py-1 rounded border border-slate-300 bg-white text-slate-700 text-[10px]">Mark FP</button>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
