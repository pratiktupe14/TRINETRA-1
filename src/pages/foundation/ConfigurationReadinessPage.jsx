import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function ConfigurationReadinessPage({ refreshSignal }) {
  const [cfg, setCfg] = useState(null);
  const [storage, setStorage] = useState({ locations: [], adapters: [] });
  const [flags, setFlags] = useState([]);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try {
      const [c, s, f] = await Promise.all([
        apiFetch('/api/v3/foundation/config-summary'),
        apiFetch('/api/v3/foundation/storage'),
        apiFetch('/api/v3/foundation/feature-flags'),
      ]);
      setCfg(c);
      setStorage(s);
      setFlags(f?.items || []);
    } catch (err) {
      setError(err?.message || 'Failed to load configuration readiness.');
    }
  }, []);

  useEffect(() => {
    load();
  }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Configuration &amp; Readiness</h1>
        <p className="text-xs text-slate-500">
          Sanitized read-only configuration (Schema {cfg?.schema_version || '3.0.0'}) • Credentials redacted • No editable security controls
        </p>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-semibold text-slate-700 uppercase mb-2">Storage Locations</div>
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-100">
                <th className="py-1.5 pr-2">Root</th>
                <th className="py-1.5 pr-2">Mode</th>
                <th className="py-1.5">Status</th>
              </tr>
            </thead>
            <tbody>
              {(storage.locations || []).map((loc) => (
                <tr key={loc.key} className="border-b border-slate-50 last:border-0">
                  <td className="py-1.5 pr-2 font-medium text-slate-800">{loc.label}</td>
                  <td className="py-1.5 pr-2 text-slate-500">{loc.read_only ? 'READ_ONLY' : 'WRITABLE'}</td>
                  <td className="py-1.5 font-semibold text-slate-700">{loc.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <div className="text-xs font-semibold text-slate-700 uppercase mb-2">Storage Adapters</div>
          <table className="w-full text-xs">
            <thead>
              <tr className="text-left text-slate-500 border-b border-slate-100">
                <th className="py-1.5 pr-2">Adapter</th>
                <th className="py-1.5 pr-2">Status</th>
                <th className="py-1.5">Phase</th>
              </tr>
            </thead>
            <tbody>
              {(storage.adapters || []).map((a) => (
                <tr key={a.adapter} className="border-b border-slate-50 last:border-0">
                  <td className="py-1.5 pr-2 font-medium text-slate-800">{a.adapter}</td>
                  <td className="py-1.5 pr-2 font-semibold text-slate-700">{a.status}</td>
                  <td className="py-1.5 text-slate-500">{a.planned_phase}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="text-xs font-semibold text-slate-700 uppercase mb-2">Feature Flags (Separated From Authorization)</div>
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left text-slate-500 border-b border-slate-100">
              <th className="py-1.5 pr-2">Flag</th>
              <th className="py-1.5 pr-2">Enabled</th>
              <th className="py-1.5 pr-2">Authorized</th>
              <th className="py-1.5">Scope &amp; Safety Note</th>
            </tr>
          </thead>
          <tbody>
            {flags.map((fl) => (
              <tr key={fl.flag_id} className="border-b border-slate-50 last:border-0">
                <td className="py-1.5 pr-2 font-medium text-slate-800">{fl.name}</td>
                <td className="py-1.5 pr-2">{fl.enabled ? 'TRUE' : 'FALSE'}</td>
                <td className="py-1.5 pr-2">{fl.authorization_granted ? 'TRUE' : 'FALSE'}</td>
                <td className="py-1.5 text-slate-600">{fl.scope} — {fl.safety_note}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
