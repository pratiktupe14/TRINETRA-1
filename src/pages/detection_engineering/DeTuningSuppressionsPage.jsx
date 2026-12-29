import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeTuningSuppressionsPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [ruleId, setRuleId] = useState('');
  const [hostPattern, setHostPattern] = useState('*-lab-*');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/detection/suppressions');
      setItems(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load suppressions.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  const add = async () => {
    if (!ruleId.trim() || !reason.trim()) return;
    setError('');
    try {
      await apiFetch('/api/v3/detection/suppressions', {
        method: 'POST',
        body: JSON.stringify({ rule_id: ruleId.trim(), host_pattern: hostPattern.trim() || '*', reason: reason.trim() }),
      });
      setRuleId(''); setReason('');
      await load();
    } catch (e) { setError(e?.message || 'Creating suppressions requires local operator token.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Tuning &amp; Suppression Rules</h1>
        <p className="text-xs text-slate-500">Time-bounded allowlists for offline replay false-positive suppression</p>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-4 gap-2 bg-white p-3 rounded-xl border border-slate-200 shadow-sm">
        <input value={ruleId} onChange={(e) => setRuleId(e.target.value)} placeholder="Rule ID" className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-mono" />
        <input value={hostPattern} onChange={(e) => setHostPattern(e.target.value)} placeholder="Host glob (*)" className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs font-mono" />
        <input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Operator rationale" className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs" />
        <button onClick={add} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium">Add Suppression</button>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr><th className="p-3">Suppression ID</th><th className="p-3">Rule ID</th><th className="p-3">Host Pattern</th><th className="p-3">Reason</th><th className="p-3">Active</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((s) => (
              <tr key={s.suppression_id}>
                <td className="p-3 font-mono">{s.suppression_id}</td>
                <td className="p-3 font-mono">{s.rule_id}</td>
                <td className="p-3 font-mono">{s.host_pattern}</td>
                <td className="p-3">{s.reason}</td>
                <td className="p-3">{s.active ? 'YES' : 'NO'}</td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan={5} className="p-4 text-center text-slate-400">No suppression rules configured yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
