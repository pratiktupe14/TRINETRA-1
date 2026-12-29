import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function PwmDigitalTwinPage({ refreshSignal }) {
  const [twin, setTwin] = useState(null);
  const [adv, setAdv] = useState(null);
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [t, a] = await Promise.all([
        apiFetch('/api/v3/predictive-world-model/phase9-9e/digital-twin'),
        apiFetch('/api/v3/predictive-world-model/phase9-9e/advisories'),
      ]);
      setTwin(t);
      setAdv(a);
    } catch (x) {
      setErr(x?.message || 'Failed to load Predictive Digital Twin & CyberHeal advisory.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const snap = twin?.digital_twin_snapshot || {};
  const bridge = twin?.incident_bridge_hard_negatives || {};
  const advisories = adv?.items || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Predictive Digital Twin &amp; CyberHeal Advisory (Phase 9.9E)</h1>
          <p className="text-xs text-slate-500">OBSERVED vs PREDICTED timelines strictly separated • PREDICTED never promoted to OBSERVED • Guardian mandatory • Remediation disabled</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-emerald-800 text-xs font-mono font-semibold">
          Guardian Required: TRUE
        </span>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="text-xs font-semibold text-slate-700">Predictive Digital Twin Snapshot</div>
          <div className="text-xs font-mono text-slate-600">ID: {snap.twin_snapshot_id || '—'} | Model: {snap.model_id || '—'}</div>
          <div className="grid grid-cols-2 gap-2 mt-2">
            <div className="rounded-lg border border-blue-200 bg-blue-50 p-3">
              <div className="text-[11px] font-semibold text-blue-700">OBSERVED TIMELINE</div>
              <div className="text-xs font-mono mt-1">Step: {snap.observed_timeline?.step ?? '—'}</div>
              <div className="text-xs font-mono">Risk: {snap.observed_timeline?.risk_score ?? '—'}</div>
            </div>
            <div className="rounded-lg border border-purple-200 bg-purple-50 p-3">
              <div className="text-[11px] font-semibold text-purple-700">PREDICTED TIMELINE</div>
              <div className="text-xs font-mono mt-1">Step: {snap.predicted_timeline?.step ?? '—'}</div>
              <div className="text-xs font-mono">Risk: {snap.predicted_timeline?.risk_score ?? '—'}</div>
            </div>
          </div>
          <div className="text-xs text-slate-500 mt-1">Incident bridge hard-negative check: <span className="font-mono font-semibold">{bridge.passed ? 'PASSED' : 'PENDING'}</span> ({bridge.hard_negative_pred_vs_healthy || '—'})</div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
          <div className="text-xs font-semibold text-slate-700">CyberHeal Advisory Packets ({advisories.length})</div>
          {advisories.map((a) => (
            <div key={a.advisory_id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-1">
              <div className="font-mono font-semibold">{a.advisory_id} ({a.model_id})</div>
              <div className="text-slate-700">{a.explanation}</div>
              <div className="font-mono text-slate-600">
                roles={a.canonical_roles_count} | evidence={a.evidence_class} | guardian={String(a.guardian_required)} | remediation={String(a.remediation_authorized)}
              </div>
              <div className="text-slate-500">{a.recommended_defensive_review}</div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
