import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function DataIntegrityMigrationPage({ refreshSignal }) {
  const [integ, setInteg] = useState(null);
  const [mig, setMig] = useState(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    setError('');
    try {
      const [i, m] = await Promise.all([apiFetch('/api/v3/storage/integrity'), apiFetch('/api/v3/storage/migrations')]);
      setInteg(i); setMig(m);
    } catch (e) { setError(e?.message || 'Error'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const leg = integ?.legacy_sqlite || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Data Integrity &amp; Migration</h1>
        <p className="text-xs text-slate-500">Legacy SQLite read-only protection &amp; Alembic V3 revision readiness</p>
      </div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1 text-xs">
          <div className="font-semibold text-slate-800 uppercase mb-2">Legacy Operational SQLite (Read-Only)</div>
          <div>Status: <strong>{leg.status || '—'}</strong></div>
          <div>PRAGMA integrity_check: <strong>{leg.integrity_check || '—'}</strong></div>
          <div>Foreign key violations: <strong>{leg.fk_violations ?? '—'}</strong></div>
          <div>Audit events / broken links: <strong>{leg.audit_events_count ?? 0} / {leg.audit_chain_broken_links ?? 0}</strong></div>
          <div>Historical approvals preserved without expiry: <strong>{String(integ?.historical_approvals_preserved ?? true)}</strong></div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1 text-xs">
          <div className="font-semibold text-slate-800 uppercase mb-2">Alembic V3 Migrations</div>
          <div>Config: <span className="font-mono">{mig?.alembic_config || '—'}</span></div>
          <div>Target revision: <span className="font-mono">{mig?.target_revision || '—'}</span></div>
          <div>Status: <strong>{mig?.status || '—'}</strong></div>
          <div>Applied to PostgreSQL: <strong>{String(mig?.postgresql_applied ?? false)}</strong></div>
        </div>
      </div>
    </div>
  );
}
