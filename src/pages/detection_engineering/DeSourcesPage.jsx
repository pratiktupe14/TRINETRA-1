import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeSourcesPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const r = await apiFetch('/api/v3/detection/sources');
      setItems(r?.items || []);
    } catch (e) { setError(e?.message || 'Failed to load detection sources.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Detection Rule Sources &amp; Integrity</h1>
        <p className="text-xs text-slate-500">Verified local hashes, licenses, compiler engines &amp; .crdownload preservation</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left">
          <thead className="bg-slate-50 text-slate-500 uppercase text-[11px] border-b border-slate-200">
            <tr>
              <th className="p-3">Source</th><th className="p-3">Format</th><th className="p-3">Files / Unique</th>
              <th className="p-3">Compiled / Skipped</th><th className="p-3">Engine</th><th className="p-3">License</th><th className="p-3">Integrity</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((s) => (
              <tr key={s.source_id} className="hover:bg-slate-50">
                <td className="p-3">
                  <div className="font-semibold text-slate-900">{s.display_name}</div>
                  <div className="text-[11px] text-slate-500 font-mono">{s.source_path}</div>
                  <div className="text-[11px] text-amber-700 mt-0.5">{s.safety_notes}</div>
                </td>
                <td className="p-3 font-mono">{s.rule_format}</td>
                <td className="p-3">{s.rule_files_total.toLocaleString()} / {s.unique_rule_count.toLocaleString()}{s.duplicate_count > 0 && <div className="text-[11px] text-amber-600">{s.duplicate_count} dup IDs</div>}</td>
                <td className="p-3">{s.compiled_count.toLocaleString()} / {s.skipped_unsupported_count.toLocaleString()}</td>
                <td className="p-3 font-mono">{s.engine_name} {s.engine_version}</td>
                <td className="p-3">{s.license}<div className="text-[10px] text-slate-400">{s.commercial_use_status}</div></td>
                <td className="p-3">
                  <span className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-mono text-[10px]">{s.integrity_status}</span>
                  <div className="text-[10px] text-slate-400 font-mono mt-1 truncate max-w-[160px]" title={s.sha256_or_tree_hash}>{s.sha256_or_tree_hash}</div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
