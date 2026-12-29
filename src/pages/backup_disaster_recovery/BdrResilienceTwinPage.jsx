import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BdrResilienceTwinPage({ refreshSignal }) {
  const [twin, setTwin] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setTwin(await apiFetch('/api/v3/backup-recovery/digital-twin')); }
    catch (x) { setErr(x?.message || 'Failed to load recovery digital twin.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Ransomware Resilience &amp; Recovery Digital Twin</h1>
        <p className="text-xs text-slate-500">Benign integrity-failure simulations only — zero real ransomware or malware executed; operational resilience remains UNVERIFIED</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm text-xs space-y-2">
        <div className="grid sm:grid-cols-3 gap-3">
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200"><div className="text-slate-500 text-[11px]">Twin State</div><div className="font-mono font-semibold mt-0.5">{twin?.current_state || 'ISOLATED_RESEARCH_ONLY'}</div></div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200"><div className="text-slate-500 text-[11px]">Measured RTO (BR40 ms)</div><div className="font-mono font-semibold mt-0.5">{twin?.measured_rto_ms ?? '-'}</div></div>
          <div className="p-3 rounded-lg bg-slate-50 border border-slate-200"><div className="text-slate-500 text-[11px]">Target RPO (s)</div><div className="font-mono font-semibold mt-0.5">{twin?.predicted_rpo_s ?? 3600}</div></div>
        </div>
        <div className="pt-2">
          <div className="font-semibold text-slate-700 mb-1">Evidence Separation</div>
          <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
            {(twin?.evidence_classes || twin?.evidence_separation || []).map((c) => (
              <span key={c} className="px-2 py-0.5 rounded bg-amber-50 border border-amber-200 text-amber-800">{c}</span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
