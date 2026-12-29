import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function BdrCommandCentrePage({ refreshSignal }) {
  const [data, setData] = useState(null);
  const [err, setErr] = useState('');
  const load = useCallback(async () => {
    setErr('');
    try { setData(await apiFetch('/api/v3/backup-recovery/overview')); }
    catch (x) { setErr(x?.message || 'Failed to load Backup & DR overview.'); }
  }, []);
  useEffect(() => { load(); }, [load, refreshSignal]);

  const m = data?.metrics || {};
  const r321 = data?.readiness_321 || {};
  const enc = data?.encryption || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Backup &amp; Disaster Recovery Command Centre</h1>
        <p className="text-xs text-slate-500">Phase 9.13 · Governed disposable backups, AES-256-GCM encryption readiness, honest 3-2-1 status &amp; Guardian safety</p>
      </div>
      {err && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{err}</div>}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          ['BR01–BR40 Passed', `${m.passed ?? '-'} / ${m.total_scenarios ?? 40}`],
          ['Verified Backups', m.verified_backups ?? '-'],
          ['Verified Restores', m.verified_restores ?? '-'],
          ['SQLite Integrity', data?.db_integrity || '-'],
          ['3-2-1 Rule Met', String(Boolean(r321.overall_321_met))],
          ['Immutability Verified', String(Boolean(r321.immutability_verified))],
          ['Plaintext Keys Exposed', String(enc.plaintext_key_exposed ?? false)],
          ['Host Remediations', String(m.host_remediations_executed ?? 0)],
        ].map(([k, v]) => (
          <div key={k} className="bg-white rounded-xl border border-slate-200 p-3 shadow-sm">
            <div className="text-[11px] text-slate-500">{k}</div>
            <div className="text-lg font-semibold font-mono text-slate-900 mt-0.5">{v}</div>
          </div>
        ))}
      </div>
      <div className="grid md:grid-cols-2 gap-3">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
          <h2 className="font-semibold text-slate-800 uppercase tracking-wide">3-2-1 Readiness (Honest Classification)</h2>
          <p className="text-slate-600">{r321.honest_note || 'Local same-drive repositories only.'}</p>
          <div className="font-mono text-[11px] space-y-1">
            <div>Copies: {r321.rule_3_copies?.measured_copies ?? 0} / 3 (met={String(Boolean(r321.rule_3_copies?.met))})</div>
            <div>Media types: {r321.rule_2_media_types?.measured_media ?? 0} / 2 (met={String(Boolean(r321.rule_2_media_types?.met))})</div>
            <div>Off-device: {r321.rule_1_offsite_copy?.measured_offsite ?? 0} / 1 (met={String(Boolean(r321.rule_1_offsite_copy?.met))})</div>
          </div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
          <h2 className="font-semibold text-slate-800 uppercase tracking-wide">Encryption &amp; Safety Invariants</h2>
          <div className="font-mono text-[11px] space-y-1 text-slate-700">
            <div>Provider: {enc.provider_type || 'N/A'}</div>
            <div>Production KMS Configured: {String(Boolean(enc.production_kms_configured))}</div>
            <div>Crypto Library Available: {String(Boolean(enc.crypto_library_available))}</div>
            <div>Key Rotation Ready: {String(Boolean(enc.key_rotation_ready))}</div>
            <div>SAFE_MODE={String(data?.safety?.SAFE_MODE ?? true)} · HOST_DISABLED={String(data?.safety?.HOST_DISABLED ?? true)}</div>
          </div>
        </div>
      </div>
    </div>
  );
}
