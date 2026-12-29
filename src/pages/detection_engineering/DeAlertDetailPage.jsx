import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeAlertDetailPage({ refreshSignal }) {
  const [alertId, setAlertId] = useState('');
  const [detail, setDetail] = useState(null);
  const [error, setError] = useState('');

  const loadFirst = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/detection/alerts?limit=1');
      if (r?.items?.[0]) {
        setAlertId(r.items[0].alert_id);
        setDetail(await apiFetch(`/api/v3/detection/alerts/${r.items[0].alert_id}`));
      }
    } catch (e) { setError(e?.message || 'Failed to load alert detail.'); }
  }, []);

  useEffect(() => { loadFirst(); }, [loadFirst, refreshSignal]);

  const inspect = async () => {
    if (!alertId.trim()) return;
    setError('');
    try {
      setDetail(await apiFetch(`/api/v3/detection/alerts/${alertId.trim()}`));
    } catch (e) { setError(e?.message || 'Alert not found.'); setDetail(null); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Alert Evidence &amp; Transition Audit</h1>
        <p className="text-xs text-slate-500">Matched telemetry fields, rule provenance &amp; append-only state transition history</p>
      </div>
      <div className="flex gap-2 bg-white p-3 rounded-xl border border-slate-200 shadow-sm">
        <input value={alertId} onChange={(e) => setAlertId(e.target.value)} placeholder="Enter alert_id..." className="flex-1 border border-slate-300 rounded-lg px-3 py-1.5 text-xs font-mono" />
        <button onClick={inspect} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs">Load Alert</button>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {detail && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
            <h2 className="font-semibold text-sm">{detail.rule_title}</h2>
            <div><span className="text-slate-500">Alert ID:</span> <span className="font-mono">{detail.alert_id}</span></div>
            <div><span className="text-slate-500">State:</span> <span className="font-semibold">{detail.state}</span> · <span className="text-slate-500">Severity:</span> {detail.severity} · <span className="text-slate-500">Confidence:</span> {detail.confidence}</div>
            <div><span className="text-slate-500">Host / Scenario:</span> {detail.host} / {detail.scenario_id}</div>
            <div><span className="text-slate-500">ATT&amp;CK:</span> <span className="font-mono">{(detail.attack_techniques || []).join(', ') || 'None'}</span></div>
            <pre className="bg-slate-50 border border-slate-200 rounded p-2 text-[11px] font-mono overflow-x-auto">{JSON.stringify(detail.evidence_json, null, 2)}</pre>
          </div>
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <h2 className="text-xs font-semibold uppercase text-slate-600 mb-2">Append-Only Transition Log</h2>
            <div className="space-y-2 text-xs">
              {(detail.transitions || []).map((t, i) => (
                <div key={i} className="p-2 rounded border border-slate-100">
                  <div className="font-mono font-semibold">{t.from_state} &rarr; {t.to_state}</div>
                  <div className="text-slate-600">{t.rationale}</div>
                  <div className="text-[10px] text-slate-400">{t.actor} • {t.transitioned_at}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
