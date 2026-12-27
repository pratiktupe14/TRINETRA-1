import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function SecurityPosturePage({ refreshSignal }) {
  const [posture, setPosture] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    (async () => {
      try {
        setError('');
        const res = await apiFetch('/api/v1/endpoint/posture');
        setPosture(res);
      } catch (e) {
        setError(e?.message || 'Failed to load security posture');
      } finally {
        setLoading(false);
      }
    })();
  }, [refreshSignal]);

  if (loading) return <div className="p-6 text-sm text-slate-500">Loading security posture…</div>;
  if (error) return <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700">{error}</div>;

  const av = posture?.antivirus || {};
  const fw = posture?.firewall || {};
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-lg font-semibold text-slate-900">Security Posture</h1>
        <p className="text-xs text-slate-500">Read-only Antivirus &amp; Firewall discovery (no scans triggered, zero rules modified).</p>
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
          <div className="text-sm font-semibold text-slate-900">Antivirus Protection</div>
          <div className="flex justify-between"><span className="text-slate-500">Provider</span><span>{av.engine_name || 'UNKNOWN'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Posture</span><span className="font-semibold">{av.posture || 'UNKNOWN'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Real-Time Protection</span><span>{av.real_time_protection === null || av.real_time_protection === undefined ? 'UNKNOWN' : String(av.real_time_protection)}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Signature Version</span><span className="font-mono">{av.signature_version || 'UNAVAILABLE'}</span></div>
        </div>
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-2 text-xs">
          <div className="text-sm font-semibold text-slate-900">Firewall Protection</div>
          <div className="flex justify-between"><span className="text-slate-500">Engine</span><span>{fw.engine_name || 'UNKNOWN'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Posture</span><span className="font-semibold">{fw.posture || 'UNKNOWN'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Default Inbound</span><span>{fw.default_inbound_policy || 'UNKNOWN'}</span></div>
          <div className="flex justify-between"><span className="text-slate-500">Profiles Reported</span><span>{(fw.profiles || []).length}</span></div>
        </div>
      </div>
    </div>
  );
}
