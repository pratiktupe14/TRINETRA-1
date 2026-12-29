import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeRuleCatalogPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [search, setSearch] = useState('');
  const [sourceId, setSourceId] = useState('');
  const [severity, setSeverity] = useState('');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const q = new URLSearchParams({ limit: '40' });
      if (search.trim()) q.set('search', search.trim());
      if (sourceId) q.set('source_id', sourceId);
      if (severity) q.set('severity', severity);
      const r = await apiFetch(`/api/v3/detection/rules?${q.toString()}`);
      setItems(r?.items || []);
      setTotal(r?.total ?? 0);
    } catch (e) { setError(e?.message || 'Failed to load rule catalog.'); }
  }, [search, sourceId, severity]);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-lg font-semibold text-slate-900">Unified Detection Rule Catalog</h1>
          <p className="text-xs text-slate-500">Searchable SigmaHQ, Elastic TOML/EQL, Elastic YARA &amp; YARA Community rules ({total.toLocaleString()} matching)</p>
        </div>
      </div>
      <div className="flex flex-wrap gap-2 bg-white p-3 rounded-xl border border-slate-200 shadow-sm">
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search title, ID, technique (e.g. T1059)..." className="flex-1 min-w-[200px] border border-slate-300 rounded-lg px-3 py-1.5 text-xs" />
        <select value={sourceId} onChange={(e) => setSourceId(e.target.value)} className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs">
          <option value="">All Sources</option>
          <option value="sigma_hq">SigmaHQ</option>
          <option value="elastic_protection_toml">Elastic TOML (EQL)</option>
          <option value="elastic_protection_yara">Elastic YARA</option>
          <option value="yara_community">YARA Community</option>
        </select>
        <select value={severity} onChange={(e) => setSeverity(e.target.value)} className="border border-slate-300 rounded-lg px-2.5 py-1.5 text-xs">
          <option value="">All Severities</option>
          <option value="CRITICAL">CRITICAL</option>
          <option value="HIGH">HIGH</option>
          <option value="MEDIUM">MEDIUM</option>
          <option value="LOW">LOW</option>
        </select>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr><th className="p-3">Title / UID</th><th className="p-3">Source</th><th className="p-3">Severity</th><th className="p-3">Product / Category</th><th className="p-3">ATT&amp;CK</th><th className="p-3">Compile Status</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((r) => (
              <tr key={r.rule_uid} className="hover:bg-slate-50">
                <td className="p-3"><div className="font-medium text-slate-900">{r.title}</div><div className="text-[10px] text-slate-400 font-mono">{r.rule_uid}</div></td>
                <td className="p-3 font-mono text-[11px]">{r.source_id}</td>
                <td className="p-3"><span className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${r.severity === 'CRITICAL' ? 'bg-red-100 text-red-700' : r.severity === 'HIGH' ? 'bg-orange-100 text-orange-700' : 'bg-slate-100 text-slate-700'}`}>{r.severity}</span></td>
                <td className="p-3">{r.logsource_product || '-'} / {r.logsource_category || '-'}</td>
                <td className="p-3 font-mono text-[11px]">{(r.attack_techniques || []).slice(0, 4).join(', ') || '-'}</td>
                <td className="p-3 font-mono text-[10px]">{r.compile_status}{r.action_suppressed_count > 0 && <div className="text-amber-700">kill_process suppressed ({r.action_suppressed_count})</div>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
