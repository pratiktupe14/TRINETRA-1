import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeRuleDetailPage({ refreshSignal }) {
  const [query, setQuery] = useState('');
  const [rule, setRule] = useState(null);
  const [error, setError] = useState('');

  const loadSample = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/detection/rules?source_id=sigma_hq&limit=1');
      if (r?.items?.[0]) {
        setQuery(r.items[0].rule_uid);
        setRule(await apiFetch(`/api/v3/detection/rules/${encodeURIComponent(r.items[0].rule_uid)}`));
      }
    } catch (e) { setError(e?.message || 'Failed to load sample rule.'); }
  }, []);

  useEffect(() => { loadSample(); }, [loadSample, refreshSignal]);

  const fetchRule = async () => {
    if (!query.trim()) return;
    setError('');
    try {
      setRule(await apiFetch(`/api/v3/detection/rules/${encodeURIComponent(query.trim())}`));
    } catch (e) { setError(e?.message || 'Rule not found.'); setRule(null); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Rule Detail Inspector</h1>
        <p className="text-xs text-slate-500">Read-only rule metadata, ATT&amp;CK mappings, license provenance &amp; raw snippet</p>
      </div>
      <div className="flex gap-2 bg-white p-3 rounded-xl border border-slate-200 shadow-sm">
        <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Enter rule_uid or rule_id..." className="flex-1 border border-slate-300 rounded-lg px-3 py-1.5 text-xs font-mono" />
        <button onClick={fetchRule} className="px-3 py-1.5 rounded-lg bg-slate-900 text-white text-xs font-medium">Inspect</button>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {rule && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
            <h2 className="font-semibold text-slate-900 text-sm">{rule.title}</h2>
            <div><span className="text-slate-500">Source:</span> <span className="font-mono">{rule.source_id}</span></div>
            <div><span className="text-slate-500">Format:</span> <span className="font-mono">{rule.rule_format}</span></div>
            <div><span className="text-slate-500">Severity:</span> <span className="font-semibold">{rule.severity}</span></div>
            <div><span className="text-slate-500">Status:</span> <span className="font-mono">{rule.status}</span></div>
            <div><span className="text-slate-500">License:</span> {rule.license}</div>
            <div><span className="text-slate-500">ATT&amp;CK:</span> <span className="font-mono">{(rule.attack_techniques || []).join(', ') || 'None'}</span></div>
            <div><span className="text-slate-500">Duplicate ID Flag:</span> {rule.is_duplicate ? 'Yes' : 'No'}</div>
            <div><span className="text-slate-500">Suppressed kill_process:</span> {rule.action_suppressed_count}</div>
            <div className="text-[11px] text-slate-400 break-all font-mono">{rule.relative_path}</div>
          </div>
          <div className="lg:col-span-2 bg-slate-950 text-slate-100 rounded-xl p-4 shadow-sm overflow-x-auto">
            <div className="text-[11px] uppercase text-slate-400 mb-2">Read-Only Raw Rule Snippet</div>
            <pre className="text-[11px] font-mono whitespace-pre-wrap">{rule.raw_snippet}</pre>
          </div>
        </div>
      )}
    </div>
  );
}
