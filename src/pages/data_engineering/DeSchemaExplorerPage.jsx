import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DeSchemaExplorerPage({ refreshSignal }) {
  const [schemas, setSchemas] = useState([]);
  const [semSchemas, setSemSchemas] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [r, s] = await Promise.all([
        apiFetch('/api/v3/data-engineering/schemas'),
        apiFetch('/api/v3/data-engineering/semantic/schemas'),
      ]);
      setSchemas(r?.items || []);
      setSemSchemas(s?.items || []);
    } catch (e) {
      setError(e?.message || 'Failed to load schemas.');
    }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Data Engineering Schema Explorer</h1>
        <p className="text-xs text-slate-500">{schemas.length} core/legacy schemas + {semSchemas.length} semantic knowledge schemas (v3.1.0) • Domain A/B isolated</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="text-xs font-semibold text-slate-700">Core &amp; Isolated Legacy Schemas ({schemas.length})</div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        {schemas.map((s) => {
          const isLegacy = s.compatible_with_v3_parquet === false;
          return (
            <div key={s.schema_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
              <div className="flex items-center justify-between gap-2">
                <div className="font-mono text-xs font-semibold text-slate-900">{s.schema_id}</div>
                <span className={`px-2 py-0.5 rounded-full border text-[10px] font-semibold ${isLegacy ? 'bg-amber-50 text-amber-800 border-amber-200' : 'bg-emerald-50 text-emerald-700 border-emerald-200'}`}>
                  {isLegacy ? 'LEGACY ISOLATED' : `v${s.version}`}
                </span>
              </div>
              <div className="text-[11px] text-slate-500">Domain: {s.domain}{s.ml_task ? ` • Task: ${s.ml_task}` : ''}</div>
              {s.notes && <div className="text-xs text-slate-600">{s.notes}</div>}
              {Array.isArray(s.columns) && s.columns.length > 0 && (
                <div className="border-t border-slate-100 pt-2 flex flex-wrap gap-1.5">
                  {s.columns.map(([name, typ]) => (
                    <span key={name} className="px-2 py-0.5 rounded bg-slate-50 border border-slate-200 text-[10px] font-mono text-slate-700">{name}: <span className="text-slate-500">{typ}</span></span>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>
      <div className="text-xs font-semibold text-slate-700 pt-2">Phase 9.0E Semantic Knowledge Schemas (v3.1.0, {semSchemas.length})</div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-3">
        {semSchemas.map((s) => (
          <div key={s.schema_id} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2">
            <div className="flex items-center justify-between gap-2">
              <div className="font-mono text-xs font-semibold text-slate-900">{s.schema_id}</div>
              <span className="px-2 py-0.5 rounded-full border text-[10px] font-semibold bg-blue-50 text-blue-700 border-blue-200">PK: {s.primary_key}</span>
            </div>
            <div className="text-[11px] text-slate-500">Domain: {s.domain} • Required: {(s.required || []).join(', ')}</div>
            <div className="border-t border-slate-100 pt-2 flex flex-wrap gap-1.5">
              {(s.columns || []).map(([name, typ]) => (
                <span key={name} className="px-2 py-0.5 rounded bg-slate-50 border border-slate-200 text-[10px] font-mono text-slate-700">{name}: <span className="text-slate-500">{typ}</span></span>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
