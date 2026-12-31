import React, { useEffect, useMemo, useRef, useState } from 'react';
import { Search, ArrowRight, ShieldAlert, Server, Compass } from 'lucide-react';
import { ALL_NAV_ITEMS } from '../../config/navigation';

export default function CommandPalette({
  open,
  onClose,
  onNavigate,
  incidents = [],
  hosts = [],
  initialQuery = '',
}) {
  const [query, setQuery] = useState(initialQuery);
  const [activeIdx, setActiveIdx] = useState(0);
  const inputRef = useRef(null);

  useEffect(() => {
    if (open) {
      setQuery(initialQuery || '');
      setActiveIdx(0);
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open, initialQuery]);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    const moduleHits = ALL_NAV_ITEMS.filter(
      (item) =>
        !q ||
        item.id.toLowerCase().includes(q) ||
        item.label.toLowerCase().includes(q) ||
        item.groupLabel.toLowerCase().includes(q) ||
        item.description.toLowerCase().includes(q)
    ).map((item) => ({
      id: `nav-${item.id}`,
      routeId: item.id,
      kind: 'Module',
      label: item.label,
      subtitle: `${item.groupLabel} — ${item.description}`,
      icon: item.icon || Compass,
      action: () => onNavigate(item.id),
    }));

    const incidentHits = (incidents || [])
      .filter(
        (inc) =>
          q &&
          (inc.id?.toLowerCase().includes(q) ||
            inc.title?.toLowerCase().includes(q) ||
            inc.target_ip?.toLowerCase().includes(q))
      )
      .slice(0, 5)
      .map((inc) => ({
        id: `inc-${inc.id}`,
        kind: 'Incident',
        label: `${inc.id}: ${inc.title}`,
        subtitle: `Status: ${inc.status} • Target: ${inc.target_ip || 'N/A'}`,
        icon: ShieldAlert,
        action: () => onNavigate('incident_management', { incidentId: inc.id }),
      }));

    const hostHits = (hosts || [])
      .filter(
        (h) =>
          q &&
          (h.ip?.toLowerCase().includes(q) || h.hostname?.toLowerCase().includes(q))
      )
      .slice(0, 5)
      .map((h) => ({
        id: `host-${h.ip}`,
        kind: 'Host',
        label: h.ip,
        subtitle: `${h.hostname || h.role} • Criticality: ${h.criticality || 'UNKNOWN'}`,
        icon: Server,
        action: () => onNavigate('host_intelligence', { hostIp: h.ip }),
      }));

    return [...moduleHits, ...incidentHits, ...hostHits].slice(0, 14);
  }, [query, incidents, hosts, onNavigate]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        setActiveIdx((i) => Math.min(results.length - 1, i + 1));
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        setActiveIdx((i) => Math.max(0, i - 1));
      } else if (e.key === 'Enter' && results[activeIdx]) {
        e.preventDefault();
        results[activeIdx].action();
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, results, activeIdx, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center pt-[12vh] px-4"
      role="dialog"
      aria-modal="true"
      aria-label="Command Palette"
    >
      <div className="fixed inset-0 bg-slate-900/30" onClick={onClose} />
      <div className="relative z-10 w-full max-w-xl bg-white border border-slate-200 rounded-xl shadow-elevated overflow-hidden">
        <div className="flex items-center gap-2.5 px-4 py-3 border-b border-slate-200">
          <Search size={16} className="text-slate-400 shrink-0" />
          <input
            ref={inputRef}
            type="text"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setActiveIdx(0);
            }}
            placeholder="Jump to module, search incident ID, host IP, or signal..."
            className="flex-1 text-sm text-slate-900 placeholder:text-slate-400 bg-transparent focus:outline-none"
          />
          <kbd className="px-1.5 py-0.5 text-[10px] font-mono bg-slate-100 text-slate-500 border border-slate-200 rounded">
            ESC
          </kbd>
        </div>

        <div className="max-h-80 overflow-y-auto py-1.5">
          {results.length === 0 ? (
            <div className="py-8 text-center text-xs text-slate-500">
              No matching navigation modules, incidents, or hosts found.
            </div>
          ) : (
            results.map((item, idx) => {
              const Icon = item.icon;
              const active = idx === activeIdx;
              return (
                <button
                  key={item.id}
                  type="button"
                  data-route-id={item.routeId || undefined}
                  onMouseEnter={() => setActiveIdx(idx)}
                  onClick={() => {
                    item.action();
                    onClose();
                  }}
                  className={`w-full px-4 py-2.5 flex items-center justify-between gap-3 text-left transition-colors ${
                    active ? 'bg-blue-50 text-blue-900' : 'text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={`p-1.5 rounded-lg border ${
                        active
                          ? 'bg-white border-blue-200 text-blue-600'
                          : 'bg-slate-50 border-slate-200 text-slate-500'
                      }`}
                    >
                      <Icon size={14} />
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs font-semibold truncate">{item.label}</div>
                      <div className="text-[11px] text-slate-500 truncate">{item.subtitle}</div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-[10px] font-medium px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
                      {item.kind}
                    </span>
                    <ArrowRight size={13} className={active ? 'text-blue-600' : 'text-slate-300'} />
                  </div>
                </button>
              );
            })
          )}
        </div>

        <div className="px-4 py-2 bg-slate-50 border-t border-slate-200 flex items-center justify-between text-[11px] text-slate-500">
          <span>Use ↑ ↓ arrows to select, Enter to navigate</span>
          <span>{ALL_NAV_ITEMS.length} Routes · 15 Domains</span>
        </div>
      </div>
    </div>
  );
}
