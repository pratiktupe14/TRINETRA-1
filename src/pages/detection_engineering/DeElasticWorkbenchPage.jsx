import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeElasticWorkbenchPage({ refreshSignal }) {
  const [ov, setOv] = useState(null);
  const [rules, setRules] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [o, r] = await Promise.all([
        apiFetch('/api/v3/detection/overview'),
        apiFetch('/api/v3/detection/rules?source_id=elastic_protection_toml&limit=25'),
      ]);
      setOv(o);
      setRules(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load Elastic workbench.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Elastic Protection Workbench (TOML/EQL)</h1>
        <p className="text-xs text-slate-500">Read-only from unconfirmed .crdownload archive (preserved unmodified) • Elastic License 2.0 (RESTRICTED)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-4 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">TOML EQL Rules</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.by_source?.elastic_protection_toml ?? 0).toLocaleString()}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Sequence Rules</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.sequence_rules ?? 0).toLocaleString()}</div></div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm"><div className="text-[11px] text-slate-500 uppercase">Duplicate Flagged</div><div className="text-xl font-semibold mt-1">{(ov?.rules?.duplicate_flagged_rules ?? 0).toLocaleString()}</div></div>
        <div className="bg-amber-50 rounded-xl border border-amber-200 p-4 shadow-sm"><div className="text-[11px] text-amber-700 uppercase">kill_process Suppressed</div><div className="text-xl font-semibold text-amber-900 mt-1">{(ov?.rules?.kill_process_actions_suppressed ?? 0).toLocaleString()}</div></div>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr><th className="p-3">Rule Name</th><th className="p-3">OS / Bucket</th><th className="p-3">EQL Event</th><th className="p-3">ATT&amp;CK</th><th className="p-3">Safety Flag</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rules.map((r) => (
              <tr key={r.rule_uid} className="hover:bg-slate-50">
                <td className="p-3 font-medium text-slate-900">{r.title}{r.is_duplicate && <span className="ml-2 px-1.5 py-0.5 rounded bg-amber-100 text-amber-700 text-[10px]">DUP</span>}</td>
                <td className="p-3">{(r.os_targets || []).join(', ')} ({r.folder_bucket})</td>
                <td className="p-3 font-mono text-[11px]">{r.logsource_category}{r.has_sequence_logic ? ' [seq]' : ''}</td>
                <td className="p-3 font-mono text-[11px]">{(r.attack_techniques || []).slice(0, 3).join(', ') || '-'}</td>
                <td className="p-3 font-mono text-[10px] text-amber-700">{r.status} ({r.action_suppressed_count})</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
