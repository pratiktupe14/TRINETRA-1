import React from 'react';
import { Lock, RotateCcw, Settings } from 'lucide-react';
import {
  Badge,
  Button,
  Card,
  CardHeader,
  NoticeBanner,
} from '../components/ui/Primitives';
import { useSettings } from '../context/SettingsContext';

export default function SettingsPage() {
  const { settings, updateSetting, resetSettings } = useSettings();

  return (
    <div className="space-y-5 max-w-4xl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold text-slate-900 tracking-tight">Settings</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Configure operator workspace density, chart rendering, polling cadence, and notifications.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={resetSettings}>
          <RotateCcw size={13} /> Reset Defaults
        </Button>
      </div>

      <NoticeBanner tone="emerald" icon={Lock} title="Read-Only Governance Locks">
        <strong>SAFE_MODE=True</strong> and the <strong>Enterprise Light Theme</strong> are locked invariants in Phase 4.0 and cannot be bypassed from browser settings.
      </NoticeBanner>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Card>
          <CardHeader title="Table & Sidebar Layout" icon={Settings} />
          <div className="space-y-4 text-xs">
            <div>
              <label className="block font-medium text-slate-800 mb-1.5">Table Row Density</label>
              <div className="flex gap-2">
                {['compact', 'comfortable'].map((d) => (
                  <button
                    key={d}
                    type="button"
                    onClick={() => updateSetting('tableDensity', d)}
                    className={`px-3 py-1.5 rounded-lg border capitalize font-medium ${
                      settings.tableDensity === d
                        ? 'bg-blue-600 text-white border-blue-600'
                        : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                    }`}
                  >
                    {d}
                  </button>
                ))}
              </div>
            </div>

            <label className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer">
              <div>
                <div className="font-medium text-slate-800">Collapsed Sidebar</div>
                <div className="text-[11px] text-slate-500">Show compact icon-only sidebar on desktop</div>
              </div>
              <input
                type="checkbox"
                checked={settings.sidebarCollapsed}
                onChange={(e) => updateSetting('sidebarCollapsed', e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
            </label>
          </div>
        </Card>

        <Card>
          <CardHeader title="Charts & Telemetry Polling" icon={Settings} />
          <div className="space-y-3 text-xs">
            <label className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer">
              <div>
                <div className="font-medium text-slate-800">Chart Gridlines</div>
                <div className="text-[11px] text-slate-500">Display subtle horizontal dashed reference lines</div>
              </div>
              <input
                type="checkbox"
                checked={settings.showGridlines}
                onChange={(e) => updateSetting('showGridlines', e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
            </label>

            <label className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer">
              <div>
                <div className="font-medium text-slate-800">Subtle Chart Transitions</div>
                <div className="text-[11px] text-slate-500">Smooth 200ms chart line/bar transitions</div>
              </div>
              <input
                type="checkbox"
                checked={settings.chartAnimations}
                onChange={(e) => updateSetting('chartAnimations', e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
            </label>

            <div>
              <label className="block font-medium text-slate-800 mb-1">Auto-Refresh Polling Interval</label>
              <select
                value={settings.autoRefreshSeconds}
                onChange={(e) => updateSetting('autoRefreshSeconds', Number(e.target.value))}
                className="w-full px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-800"
              >
                <option value={5}>Every 5 seconds (Default)</option>
                <option value={10}>Every 10 seconds</option>
                <option value={30}>Every 30 seconds</option>
                <option value={0}>Manual refresh only</option>
              </select>
            </div>
          </div>
        </Card>

        <Card>
          <CardHeader title="Notifications Preferences" icon={Settings} />
          <div className="space-y-3 text-xs">
            <label className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer">
              <div>
                <div className="font-medium text-slate-800">Enable Notification Badge</div>
                <div className="text-[11px] text-slate-500">Sync unread counts from backend events</div>
              </div>
              <input
                type="checkbox"
                checked={settings.notificationsEnabled}
                onChange={(e) => updateSetting('notificationsEnabled', e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
            </label>
            <label className="flex items-center justify-between p-2.5 rounded-lg bg-slate-50 border border-slate-200 cursor-pointer">
              <div>
                <div className="font-medium text-slate-800">High-Severity Filter in Drawer</div>
                <div className="text-[11px] text-slate-500">Highlight CRITICAL & HIGH items first</div>
              </div>
              <input
                type="checkbox"
                checked={settings.highSeverityOnlyInDrawer}
                onChange={(e) => updateSetting('highSeverityOnlyInDrawer', e.target.checked)}
                className="rounded border-slate-300 text-blue-600"
              />
            </label>
          </div>
        </Card>

        <Card>
          <CardHeader title="Read-Only Security & Theme Locks" icon={Lock} />
          <div className="space-y-2.5 text-xs">
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
              <div>
                <div className="font-medium text-slate-900">SAFE_MODE Execution Guard</div>
                <div className="text-[11px] text-slate-500">Enforced by backend & CyberHealShadowSimulator</div>
              </div>
              <Badge tone="emerald">READ-ONLY: TRUE</Badge>
            </div>
            <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex items-center justify-between">
              <div>
                <div className="font-medium text-slate-900">Interface Theme</div>
                <div className="text-[11px] text-slate-500">Light-theme enterprise SaaS specification</div>
              </div>
              <Badge tone="blue">LIGHT (LOCKED)</Badge>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
