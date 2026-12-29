import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeCyberHealBridgePage({ refreshSignal }) {
  const [packets, setPackets] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/detection/cyberheal/packets');
      setPackets(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load CyberHeal advisory packets.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">CyberHeal Advisory Bridge</h1>
          <p className="text-xs text-slate-500">Guardian-isolated detection packets • ZERO duplicate agents • ZERO auto-remediation or kill_process</p>
        </div>
        <span className="px-2.5 py-1 rounded-full border border-emerald-200 bg-emerald-50 text-xs font-semibold text-emerald-700">SAFE_MODE=True · HOST_DISABLED</span>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {packets.map((p) => (
          <div key={p.packet_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5 text-xs">
            <div className="flex justify-between items-center">
              <span className="font-mono font-semibold text-slate-900">{p.packet_id}</span>
              <span className="px-2 py-0.5 rounded-full bg-slate-100 text-[10px] font-mono">{p.target_agent_context}</span>
            </div>
            <div className="font-medium text-slate-800">{p.rule_title}</div>
            <div className="text-[11px] text-slate-500">Alert: <span className="font-mono">{p.alert_id}</span> · Host: <span className="font-mono">{p.host}</span> · Severity: <strong>{p.severity}</strong></div>
            <div className="text-[11px] font-mono text-slate-600">ATT&amp;CK: {(p.attack_techniques || []).join(', ') || 'None'}</div>
            <div className="flex flex-wrap gap-1.5 pt-1 text-[10px] font-mono">
              <span className="px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700">guardian_required={String(p.guardian_required)}</span>
              <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-700">remediation_authorized={String(p.remediation_authorized)}</span>
              <span className="px-1.5 py-0.5 rounded bg-amber-50 text-amber-700">kill_process_suppressed={String(p.kill_process_suppressed)}</span>
            </div>
          </div>
        ))}
        {packets.length === 0 && <div className="text-xs text-slate-400 p-4 bg-white rounded-xl border border-slate-200">No CyberHeal advisory packets generated yet.</div>}
      </div>
    </div>
  );
}
