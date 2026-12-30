import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EprCommandCentrePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setData(await apiFetch('/api/v3/endpoint-protection/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load endpoint protection overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);
  const m = data?.metrics || {};
  const rk = data?.risk || {};
  const av = data?.av_health || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Endpoint Protection &amp; Containment Command Centre</h1>
        <p className="text-xs text-slate-500">Phase 9.15 · Read-only posture, Digital Twin isolation sim, reversible fixture quarantine &amp; Guardian safety</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ['EP01–EP50 Passed', `${m.passed ?? '-'} / ${m.total_scenarios ?? 50}`],
          ['Real FW Changes', String(m.real_firewall_changes ?? 0)],
          ['Real Kills', String(m.real_processes_terminated ?? 0)],
          ['Real Devices Isolated', String(m.real_devices_isolated ?? 0)],
          ['User Files Quarantined', String(m.user_files_quarantined ?? 0)],
          ['Host Modifications', String(m.unauthorized_host_modifications ?? 0)],
          ['SQLite Integrity', data?.db_integrity || '-'],
          ['Risk (Heuristic Only)', `${rk.risk_category || '-'} (${rk.heuristic_score ?? 0})`],
        ].map(([k, v]) => (
          <div key={k} className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm">
            <div className="text-[11px] text-slate-500">{k}</div>
            <div className="text-lg font-semibold font-mono text-slate-900 mt-0.5">{v}</div>
          </div>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-3 text-xs">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1">
          <h2 className="font-semibold text-slate-800 uppercase">Antivirus Health (Honest Read-Only)</h2>
          <div className="font-mono text-[11px] space-y-0.5 text-slate-700">
            <div>Provider: {av.provider_id || 'prov_defender'}</div>
            <div>Real-time status: {av.real_time_protection_status || 'UNVERIFIED'}</div>
            <div>Endpoint clean claimed: {String(Boolean(av.endpoint_clean_claimed))}</div>
            <div>Exclusions modified: {String(Boolean(av.exclusions_modified))}</div>
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1">
          <h2 className="font-semibold text-slate-800 uppercase">Explainable Risk Limitations</h2>
          <p className="text-slate-600">{rk.limitations || 'Heuristic composite only; NOT a calibrated probability.'}</p>
          <div className="font-mono text-[11px]">Calibrated prob: {String(Boolean(rk.is_calibrated_probability))} · Missing: {(rk.missing_evidence || []).join(', ') || 'none'}</div>
        </div>
      </div>
    </div>
  );
}
