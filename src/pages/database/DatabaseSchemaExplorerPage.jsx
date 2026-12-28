import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DatabaseSchemaExplorerPage({ refreshSignal }) {
  const [data, setData] = useState({ tables_count: 0, tables: [] });
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setData(await apiFetch('/api/v3/storage/schema')); } catch (e) { setError(e?.message || 'Error'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Database Schema Explorer</h1>
        <p className="text-xs text-slate-500">Normalized V3 SQLAlchemy schema ({data.tables_count} tables) • Structure only (no sensitive rows)</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-xs">
            <thead><tr className="text-left text-slate-500 border-b border-slate-200 bg-slate-50/60"><th className="py-2 px-3">Table</th><th className="py-2 px-3">Cols</th><th className="py-2 px-3">FKs</th></tr></thead>
            <tbody>
              {(data.tables || []).map((t) => (
                <tr key={t.name} onClick={() => setSelected(t)} className={`border-b border-slate-100 cursor-pointer hover:bg-slate-50 ${selected?.name === t.name ? 'bg-blue-50' : ''}`}>
                  <td className="py-2 px-3 font-mono font-medium text-slate-900">{t.name}</td>
                  <td className="py-2 px-3 tabular-nums">{t.columns.length}</td>
                  <td className="py-2 px-3 tabular-nums">{t.foreign_keys.length}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          {!selected ? (
            <div className="text-xs text-slate-500 py-8 text-center">Select a table to inspect columns, primary keys, and foreign keys.</div>
          ) : (
            <div className="space-y-3">
              <div className="text-sm font-semibold font-mono text-slate-900">{selected.name}</div>
              <table className="w-full text-xs">
                <thead><tr className="text-left text-slate-500 border-b border-slate-100"><th className="py-1 pr-2">Column</th><th className="py-1 pr-2">Type</th><th className="py-1">PK/Null</th></tr></thead>
                <tbody>
                  {selected.columns.map((c) => (
                    <tr key={c.name} className="border-b border-slate-50 last:border-0">
                      <td className="py-1 pr-2 font-mono text-slate-800">{c.name}</td>
                      <td className="py-1 pr-2 text-slate-600">{c.type}</td>
                      <td className="py-1 text-slate-500">{c.primary_key ? 'PK' : (c.nullable ? 'NULL' : 'NOT NULL')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {selected.foreign_keys.length > 0 && (
                <div className="text-xs text-slate-600"><strong>Foreign keys:</strong> {selected.foreign_keys.join(', ')}</div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
