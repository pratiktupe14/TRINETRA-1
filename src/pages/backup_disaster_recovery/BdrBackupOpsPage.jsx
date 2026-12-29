import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BdrBackupOpsPage({ refreshSignal }) {
  const [sources, setSources] = useState([]);
  const [backups, setBackups] = useState([]);
  const [sourceId, setSourceId] = useState('');
  const [btype, setBtype] = useState('FULL_BACKUP');
  const [encrypt, setEncrypt] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const load = useCallback(async () => {
    setErr('');
    try {
      const [s, b] = await Promise.all([apiFetch('/api/v3/backup-recovery/sources'), apiFetch('/api/v3/backup-recovery/backups')]);
      const si = s?.items || [];
      setSources(si);
      if (!sourceId && si.length > 0) setSourceId(si[0].source_id);
      setBackups(b?.items || []);
    } catch (x) { setErr(x?.message || 'Failed to load backup operations.'); }
  }, [sourceId]);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const runBackup = async (mutateBefore = false) => {
    if (!sourceId) { setErr('Register a disposable source first.'); return; }
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/backup-recovery/backups/create', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ source_id: sourceId, backup_type: btype, encrypt, mutate_before: mutateBefore }) });
      setMsg(`Created ${r?.backup?.backup_id} (verified=${r?.verification?.verified})`);
      await load();
    } catch (x) { setErr(x?.message || 'Backup failed.'); }
  };

  const requestRestore = async (backupId) => {
    setErr(''); setMsg('');
    try {
      const r = await apiFetch('/api/v3/backup-recovery/restore/request', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ backup_id: backupId, operator: 'operator' }) });
      setMsg(`Restore request created: ${r?.request_id} (AWAITING_APPROVAL)`);
    } catch (x) { setErr(x?.message || 'Restore request failed.'); }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Create Backup, Chains &amp; Version History</h1>
        <p className="text-xs text-slate-500">FULL, INCREMENTAL, DIFFERENTIAL, snapshots, HMAC manifests &amp; AES-256-GCM encryption</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-xs text-emerald-700">{msg}</div>}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-2">
        <select aria-label="Select source" value={sourceId} onChange={(e) => setSourceId(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          {sources.length === 0 && <option value="">No source registered</option>}
          {sources.map((s) => (<option key={s.source_id} value={s.source_id}>{s.source_id} ({s.source_type})</option>))}
        </select>
        <select aria-label="Backup type" value={btype} onChange={(e) => setBtype(e.target.value)} className="text-xs border border-slate-300 rounded px-2.5 py-1.5 bg-white">
          <option>FULL_BACKUP</option><option>INCREMENTAL_BACKUP</option><option>DIFFERENTIAL_BACKUP</option><option>APPLICATION_SNAPSHOT</option><option>CONFIGURATION_SNAPSHOT</option>
        </select>
        <label className="flex items-center gap-1.5 text-xs text-slate-700"><input type="checkbox" checked={encrypt} onChange={(e) => setEncrypt(e.target.checked)} /> AES-256-GCM</label>
        <button onClick={() => runBackup(false)} className="text-xs px-3 py-1.5 rounded bg-slate-900 text-white">Create Backup</button>
        <button onClick={() => runBackup(true)} className="text-xs px-3 py-1.5 rounded bg-blue-600 text-white">Mutate &amp; Backup</button>
      </div>
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm overflow-x-auto">
        <table className="w-full text-xs text-left border-collapse">
          <thead><tr className="border-b border-slate-200 text-slate-500"><th className="py-1 pr-2">Backup ID</th><th className="py-1 pr-2">Source</th><th className="py-1 pr-2">Type</th><th className="py-1 pr-2">Parent</th><th className="py-1 pr-2">Files</th><th className="py-1 pr-2">Enc</th><th className="py-1 pr-2">Verify</th><th className="py-1 pr-2">Action</th></tr></thead>
          <tbody>{backups.map((b) => (
            <tr key={b.backup_id} className="border-b border-slate-100">
              <td className="py-1.5 pr-2 font-mono font-semibold">{b.backup_id}</td>
              <td className="py-1.5 pr-2 font-mono">{b.source_id}</td>
              <td className="py-1.5 pr-2 font-mono">{b.backup_type}</td>
              <td className="py-1.5 pr-2 font-mono">{b.parent_reference || '-'}</td>
              <td className="py-1.5 pr-2 font-mono">{b.file_count}</td>
              <td className="py-1.5 pr-2 font-mono">{b.encryption_status}</td>
              <td className="py-1.5 pr-2 font-mono">{b.verification_status}</td>
              <td className="py-1.5 pr-2"><button onClick={() => requestRestore(b.backup_id)} className="px-2 py-0.5 rounded bg-emerald-600 text-white text-[11px]">Request Restore</button></td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </div>
  );
}
