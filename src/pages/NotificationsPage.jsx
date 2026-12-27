import React, { useMemo, useState } from 'react';
import { Bell, CheckCheck, ExternalLink, RefreshCw } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  SeverityBadge,
} from '../components/ui/Primitives';
import { formatRelativeTime, formatTimestamp } from '../utils/api';

export default function NotificationsPage({
  notifications = [],
  onMarkRead,
  onMarkAllRead,
  onRefresh,
  onNavigate,
}) {
  const [severityFilter, setSeverityFilter] = useState('ALL');
  const [unreadOnly, setUnreadOnly] = useState(false);

  const filtered = useMemo(() => {
    return notifications.filter((n) => {
      if (unreadOnly && n.read) return false;
      if (severityFilter !== 'ALL' && String(n.severity || '').toUpperCase() !== severityFilter) return false;
      return true;
    });
  }, [notifications, severityFilter, unreadOnly]);

  const unreadCount = notifications.filter((n) => !n.read).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Notifications</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Backend-derived security alerts, pending approval notifications, and streaming telemetry events ({unreadCount} unread).
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={onRefresh}>
            <RefreshCw size={13} /> Refresh
          </Button>
          {unreadCount > 0 && (
            <Button variant="primary" size="sm" onClick={onMarkAllRead}>
              <CheckCheck size={13} /> Mark All Read
            </Button>
          )}
        </div>
      </div>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div className="flex items-center gap-1.5 flex-wrap">
            {['ALL', 'CRITICAL', 'HIGH', 'WARNING', 'INFO'].map((sev) => (
              <button
                key={sev}
                type="button"
                onClick={() => setSeverityFilter(sev)}
                className={`px-2.5 py-1 rounded-md text-xs font-medium border ${
                  severityFilter === sev
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'bg-white text-slate-600 border-slate-200 hover:bg-slate-50'
                }`}
              >
                {sev}
              </button>
            ))}
          </div>
          <label className="inline-flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
            <input
              type="checkbox"
              checked={unreadOnly}
              onChange={(e) => setUnreadOnly(e.target.checked)}
              className="rounded border-slate-300 text-blue-600"
            />
            Unread only
          </label>
        </div>

        <CardHeader title={`Notification History (${filtered.length})`} icon={Bell} />

        {filtered.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="No Notifications Match Current Filters"
            description="Adjust severity or unread filters, or trigger telemetry/approval workflows."
          />
        ) : (
          <div className="space-y-2.5">
            {filtered.map((n) => (
              <div
                key={n.id}
                className={`p-3.5 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                  n.read ? 'bg-white border-slate-200' : 'bg-blue-50/40 border-blue-200'
                }`}
              >
                <div className="space-y-1 min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <SeverityBadge severity={n.severity} />
                    <Badge tone="neutral">{n.category}</Badge>
                    {!n.read && <Badge tone="blue">Unread</Badge>}
                    <span className="text-[11px] text-slate-400">
                      {formatRelativeTime(n.timestamp)} ({formatTimestamp(n.timestamp)})
                    </span>
                  </div>
                  <div className="text-xs font-semibold text-slate-900">{n.title}</div>
                  <p className="text-xs text-slate-600 break-words">{n.message}</p>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {!n.read && (
                    <Button variant="secondary" size="sm" onClick={() => onMarkRead(n.id)}>
                      Mark Read
                    </Button>
                  )}
                  {(n.incident_id || n.target_module) && (
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => {
                        if (!n.read) onMarkRead(n.id);
                        onNavigate(
                          n.target_module || 'incident_management',
                          n.incident_id ? { incidentId: n.incident_id } : {}
                        );
                      }}
                    >
                      Navigate <ExternalLink size={12} />
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
