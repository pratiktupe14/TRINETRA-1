import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function NetiSourceRegistryPage({ refreshSignal }) {
  const [items, setItems] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { const r = await apiFetch('/api/v3/network-intelligence/sources'); setItems(r?.items || []); }
    catch (e) { setError(e?.message || 'Failed to load sources.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Network Dataset Source Registry</h1>
        <p className="text-xs text-slate-500">Honest classification distinguishing COMPLETE_DATASET, PARTIAL_DATASET, and PREPROCESSED_SUBSET (.rar archives)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="min-w-full text-xs text-left">
          <thead className="bg-slate-50 border-b border-slate-200 text-[10px] uppercase text-slate-600">
            <tr><th className="px-3 py-2">Source</th><th className="px-3 py-2">Classification</th><th className="px-3 py-2">Format</th><th className="px-3 py-2">Size (MB)</th><th className="px-3 py-2">Supported</th><th className="px-3 py-2">Unsupported</th></tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {items.map((s) => (
              <tr key={s.source_id} className="hover:bg-slate-50">
                <td className="px-3 py-2"><div className="font-semibold text-slate-900">{s.display_name}</div><div className="font-mono text-[10px] text-slate-500">{s.relative_path}</div></td>
                <td className="px-3 py-2"><span className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${s.classification === 'COMPLETE_DATASET' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'}`}>{s.classification}</span></td>
                <td className="px-3 py-2 font-mono">{s.format}</td>
                <td className="px-3 py-2 font-mono">{(s.size_bytes / (1024 * 1024)).toFixed(2)}</td>
                <td className="px-3 py-2 text-[11px] text-slate-600">{(s.supported_purposes || []).join(', ')}</td>
                <td className="px-3 py-2 text-[11px] text-slate-500">{(s.unsupported_purposes || []).join(', ')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
