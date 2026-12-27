import React, { useState } from 'react';
import { Bell, CheckCheck, ExternalLink } from 'lucide-react';
import { Button, Drawer, EmptyState, SeverityBadge } from '../ui/Primitives';
import { formatRelativeTime } from '../../utils/api';
import { useSettings } from '../../context/SettingsContext';

export default function NotificationDrawer({
  open,
  onClose,
  notifications = [],
  onMarkRead,
  onMarkAllRead,
  onNavigate,
}) {
  const { settings } = useSettings();
  const [severityFilter, setSeverityFilter] = useState('ALL');

  const filtered = notifications.filter((n) => {
    const sev = String(n.severity || '').toUpperCase();
    if (settings.highSeverityOnlyInDrawer && severityFilter === 'ALL') {
      return sev === 'CRITICAL' || sev === 'HIGH' || sev === 'WARNING';
    }
    if (severityFilter === 'ALL') return true;
    return sev === severityFilter;
  });

  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <Drawer
      open={open}
      onClose={onClose}
      title="Notifications"
      subtitle={`${unreadCount} unread backend event${unreadCount === 1 ? '' : 's'}`}
      widthClass="max-w-md"
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-1">
            {['ALL', 'CRITICAL', 'HIGH', 'WARNING', 'INFO'].map((sev) => (
              <button
                key={sev}
                type="button"
                onClick={() => setSeverityFilter(sev)}
                className={`px-2 py-1 rounded-md text-[11px] font-medium border transition-colors ${
                  severityFilter === sev
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                }`}
              >
                {sev}
              </button>
            ))}
          </div>
          {unreadCount > 0 && (
            <Button variant="secondary" size="sm" onClick={onMarkAllRead}>
              <CheckCheck size={13} /> Mark all read
            </Button>
          )}
        </div>

        {filtered.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="No matching notifications"
            description="Backend events, human approval alerts, and incident updates will appear here."
          />
        ) : (
          <div className="space-y-2.5">
            {filtered.map((n) => (
              <div
                key={n.id}
                className={`p-3 rounded-xl border transition-colors ${
                  n.read
                    ? 'bg-white border-slate-200'
                    : 'bg-blue-50/40 border-blue-200'
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 flex-wrap">
                    <SeverityBadge severity={n.severity} />
                    {!n.read && (
                      <span className="w-2 h-2 rounded-full bg-blue-600" title="Unread" />
                    )}
                    <span className="text-[11px] text-slate-400">
                      {formatRelativeTime(n.timestamp)}
                    </span>
                  </div>
                  {!n.read && (
                    <button
                      type="button"
                      onClick={() => onMarkRead(n.id)}
                      className="text-[11px] font-medium text-blue-600 hover:text-blue-800"
                    >
                      Mark read
                    </button>
                  )}
                </div>
                <div className="mt-1.5 text-xs font-semibold text-slate-900">{n.title}</div>
                <p className="mt-0.5 text-xs text-slate-600 leading-relaxed break-words">
                  {n.message}
                </p>
                <div className="mt-2 flex items-center justify-between gap-2">
                  <span className="text-[10px] font-mono text-slate-400">{n.category}</span>
                  {(n.incident_id || n.target_module) && (
                    <button
                      type="button"
                      onClick={() => {
                        if (!n.read) onMarkRead(n.id);
                        onNavigate(
                          n.target_module || 'incident_management',
                          n.incident_id ? { incidentId: n.incident_id } : {}
                        );
                        onClose();
                      }}
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-blue-600 hover:text-blue-800"
                    >
                      Inspect <ExternalLink size={11} />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Drawer>
  );
}
