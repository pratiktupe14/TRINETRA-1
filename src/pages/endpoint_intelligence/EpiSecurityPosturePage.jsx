import React, { useCallback, useEffect, useState } from 'react';
import { apiFetch } from '../../utils/api';

export default function EpiSecurityPosturePage({ refreshSignal }) {
  const [post, setPost] = useState(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setError('');
    try { setPost((await apiFetch('/api/v3/endpoint-intelligence/posture'))?.posture || null); }
    catch (e) { setError(e?.message || 'Failed to load security posture.'); }
  }, []);

  useEffect(() => { load(); }, [load, refreshSignal]);

  return (
    <div className="space-y-4">
      <div><h1 className="text-lg font-semibold text-slate-900">Endpoint Security Posture</h1><p className="text-xs text-slate-500">Transparent read-only AV, Firewall &amp; Backup checks • No invented universal security score</p></div>
      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-700">{error}</div>}
      {post ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
          {(post.findings || []).map((f, i) => (
            <div key={i} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-1.5">
              <div className="flex justify-between items-center"><span className="font-semibold uppercase text-slate-700">{f.control}</span><span className={`px-2 py-0.5 rounded-full text-[10px] font-mono ${f.state === 'HEALTHY' ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-800'}`}>{f.state}</span></div>
              <div className="text-slate-600">{f.explanation}</div>
            </div>
          ))}
        </div>
      ) : <div className="p-4 bg-white rounded-xl border border-slate-200 text-xs text-slate-400">No posture snapshot collected yet.</div>}
    </div>
  );
}
