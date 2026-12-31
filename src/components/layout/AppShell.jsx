import React, { useState } from 'react';
import {
  Bell,
  ChevronRight,
  KeyRound,
  Lock,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Radio,
  Search,
  Shield,
  Star,
  Unlock,
  X,
} from 'lucide-react';
import { NAV_GROUPS, findNavItem } from '../../config/navigation';
import { UNIFIED_NAV_GROUPS, getUnifiedDomainForRoute } from '../../config/unifiedNavigation';
import { useSettings } from '../../context/SettingsContext';
import { useOperatorAuth } from '../../context/OperatorAuthContext';

export default function AppShell({
  activePage,
  onNavigate,
  breadcrumbs = [],
  backendOnline,
  wsConnected,
  monitorStatus,
  pendingApprovalsCount = 0,
  unreadNotificationsCount = 0,
  onOpenCommandPalette,
  onOpenNotificationDrawer,
  children,
}) {
  const { settings, updateSetting } = useSettings();
  const { verified: operatorAuthed, modalOpen: authModalOpen, setModalOpen: setAuthModalOpen, authError, checking, unlockSession, lockSession } = useOperatorAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [tokenInput, setTokenInput] = useState('');
  const [navMode, setNavMode] = useState(() => {
    try { return window.localStorage.getItem('trinetra_nav_mode') || 'unified'; } catch { return 'unified'; }
  });
  const [navSearch, setNavSearch] = useState('');
  const [collapsedGroups, setCollapsedGroups] = useState({});
  const [recentPages, setRecentPages] = useState(() => {
    try { return JSON.parse(window.localStorage.getItem('trinetra_recent_pages') || '[]'); } catch { return []; }
  });
  const [favoritePages, setFavoritePages] = useState(() => {
    try { return JSON.parse(window.localStorage.getItem('trinetra_favorite_pages') || '[]'); } catch { return []; }
  });

  const toggleFavorite = (routeId) => {
    setFavoritePages((prev) => {
      const next = prev.includes(routeId)
        ? prev.filter((p) => p !== routeId)
        : [routeId, ...prev].slice(0, 8);
      try { window.localStorage.setItem('trinetra_favorite_pages', JSON.stringify(next)); } catch { /* ignore */ }
      return next;
    });
  };

  React.useEffect(() => {
    if (!authModalOpen) return;
    const onKey = (e) => {
      if (e.key === 'Escape') setAuthModalOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [authModalOpen, setAuthModalOpen]);

  React.useEffect(() => {
    if (!activePage) return;
    setRecentPages((prev) => {
      const next = [activePage, ...prev.filter((p) => p !== activePage)].slice(0, 4);
      try { window.localStorage.setItem('trinetra_recent_pages', JSON.stringify(next)); } catch { /* ignore */ }
      return next;
    });
  }, [activePage]);

  const toggleNavMode = () => {
    setNavMode((m) => {
      const next = m === 'unified' ? 'legacy' : 'unified';
      try { window.localStorage.setItem('trinetra_nav_mode', next); } catch { /* ignore */ }
      return next;
    });
  };

  const toggleGroup = (gid) => {
    setCollapsedGroups((prev) => ({ ...prev, [gid]: !prev[gid] }));
  };

  const activeGroups = navMode === 'unified' ? UNIFIED_NAV_GROUPS : NAV_GROUPS;
  const filteredGroups = React.useMemo(() => {
    const q = navSearch.trim().toLowerCase();
    if (!q) return activeGroups;
    return activeGroups
      .map((g) => ({
        ...g,
        items: g.items.filter((it) => `${it.label} ${it.id} ${it.description || ''}`.toLowerCase().includes(q)),
      }))
      .filter((g) => g.items.length > 0);
  }, [activeGroups, navSearch]);

  const collapsed = settings.sidebarCollapsed;
  const activeNav = findNavItem(activePage);
  const activeUnifiedDomain = navMode === 'unified' ? getUnifiedDomainForRoute(activePage) : null;
  const activeBreadcrumbGroup = activeUnifiedDomain ? activeUnifiedDomain.label : activeNav.groupLabel;

  const replayState = monitorStatus?.status || 'IDLE';
  const replayTone =
    replayState === 'RUNNING'
      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
      : replayState === 'PAUSED'
      ? 'bg-amber-50 text-amber-800 border-amber-200'
      : 'bg-slate-100 text-slate-600 border-slate-200';

  const renderSidebarContent = (isMobile = false) => (
    <div className="flex flex-col h-full bg-white border-r border-slate-200">
      {/* Brand Header */}
      <div className="h-14 px-4 border-b border-slate-200 flex items-center justify-between gap-2 shrink-0">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-blue-600 text-white flex items-center justify-center shrink-0 shadow-sm">
            <Shield size={17} />
          </div>
          {(!collapsed || isMobile) && (
            <div className="min-w-0">
              <div className="text-sm font-bold tracking-tight text-slate-900 leading-tight">
                TRINETRA
              </div>
              <div className="text-[11px] text-slate-500 leading-tight truncate">
                Cyber Defence Intelligence
              </div>
            </div>
          )}
        </div>
        {isMobile ? (
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation drawer"
            className="p-1.5 rounded-lg text-slate-500 hover:bg-slate-100"
          >
            <X size={18} />
          </button>
        ) : (
          <button
            type="button"
            onClick={() => updateSetting('sidebarCollapsed', !collapsed)}
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            data-testid="sidebar-collapse"
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 hidden lg:inline-flex"
          >
            {collapsed ? <PanelLeftOpen size={16} /> : <PanelLeftClose size={16} />}
          </button>
        )}
      </div>

      {/* Unified 15-Domain / Reversible Legacy Navigation */}
      {(!collapsed || isMobile) && (
        <div className="px-2.5 pt-2 pb-1 space-y-1.5 border-b border-slate-100 shrink-0">
          <div className="flex items-center gap-1">
            <input
              type="search"
              aria-label="Filter navigation"
              data-testid="nav-search"
              value={navSearch}
              onChange={(e) => setNavSearch(e.target.value)}
              placeholder="Filter workspaces…"
              className="w-full text-[11px] px-2 py-1 rounded-md border border-slate-200 bg-slate-50 focus:bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/25"
            />
            <button
              type="button"
              data-testid="nav-mode-toggle"
              aria-label={navMode === 'unified' ? 'Switch to legacy navigation' : 'Switch to unified 15-domain navigation'}
              onClick={toggleNavMode}
              title={navMode === 'unified' ? 'Switch to legacy navigation' : 'Switch to unified 15-domain navigation'}
              className="shrink-0 text-[10px] font-mono px-1.5 py-1 rounded border border-slate-200 bg-white text-slate-600 hover:bg-slate-100"
            >
              {navMode === 'unified' ? '15D' : 'LEG'}
            </button>
          </div>
          {favoritePages.length > 0 && !navSearch && (
            <div className="space-y-0.5 pt-0.5">
              <div className="text-[10px] font-semibold tracking-wider text-slate-400 uppercase px-1 flex items-center gap-1">
                <Star size={10} className="text-amber-500 fill-amber-400" />
                <span>Pinned</span>
              </div>
              <div className="flex flex-wrap gap-1">
                {favoritePages.map((fp) => {
                  const fi = findNavItem(fp);
                  return (
                    <button
                      key={`fav-${fp}`}
                      type="button"
                      data-route-id={fp}
                      onClick={() => { onNavigate(fp); if (isMobile) setMobileMenuOpen(false); }}
                      className={`text-[10px] px-1.5 py-0.5 rounded truncate max-w-[115px] border ${
                        activePage === fp
                          ? 'bg-blue-50 border-blue-200 text-blue-700'
                          : 'bg-amber-50/60 border-amber-200/70 text-slate-700 hover:bg-amber-50'
                      }`}
                      title={fi.label}
                    >
                      {fi.label}
                    </button>
                  );
                })}
              </div>
            </div>
          )}
          {recentPages.length > 1 && !navSearch && (
            <div className="flex flex-wrap gap-1">
              {recentPages.slice(1, 4).map((rp) => {
                const ri = findNavItem(rp);
                return (
                  <button
                    key={rp}
                    type="button"
                    onClick={() => { onNavigate(rp); if (isMobile) setMobileMenuOpen(false); }}
                    className="text-[10px] px-1.5 py-0.5 rounded bg-slate-100 hover:bg-blue-50 text-slate-600 hover:text-blue-700 truncate max-w-[110px]"
                    title={ri.label}
                  >
                    {ri.label}
                  </button>
                );
              })}
            </div>
          )}
        </div>
      )}
      <nav aria-label="Main Navigation" className="flex-1 overflow-y-auto py-2 px-2.5 space-y-1.5">
        {filteredGroups.length === 0 && (
          <div className="px-2 py-6 text-center text-[11px] text-slate-500 space-y-2">
            <div>No matching workspaces</div>
            <button
              type="button"
              onClick={() => setNavSearch('')}
              className="text-blue-600 hover:underline font-medium"
            >
              Clear filter
            </button>
          </div>
        )}
        {filteredGroups.map((group) => {
          const groupHasActive = group.items.some((it) => it.id === activePage);
          const isGroupCollapsed = Boolean(collapsedGroups[group.id]) && !groupHasActive && !navSearch;
          return (
          <div key={group.id}>
            {(!collapsed || isMobile) && (
              <button
                type="button"
                onClick={() => toggleGroup(group.id)}
                aria-expanded={!isGroupCollapsed}
                className="w-full flex items-center justify-between px-2 py-1 text-[10px] font-semibold tracking-wider text-slate-500 hover:text-slate-800 uppercase rounded hover:bg-slate-50"
              >
                <span className="truncate">{group.label}</span>
                <span className="text-slate-400 font-mono text-[10px]">{isGroupCollapsed ? '+' : group.items.length}</span>
              </button>
            )}
            {(!isGroupCollapsed || (collapsed && !isMobile)) && (
            <ul className="space-y-0.5 mt-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const isActive = activePage === item.id;
                const badgeCount =
                  item.id === 'human_approvals'
                    ? pendingApprovalsCount
                    : item.id === 'notifications'
                    ? unreadNotificationsCount
                    : 0;

                const isFav = favoritePages.includes(item.id);

                return (
                  <li key={item.id} className="group/nav flex items-center gap-0.5">
                    <button
                      type="button"
                      data-route-id={item.id}
                      aria-current={isActive ? 'page' : undefined}
                      onClick={() => {
                        onNavigate(item.id);
                        if (isMobile) setMobileMenuOpen(false);
                      }}
                      title={collapsed && !isMobile ? item.label : undefined}
                      className={`flex-1 min-w-0 flex items-center justify-between gap-2 px-2.5 py-1.5 rounded-lg text-xs font-medium transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500/25 ${
                        isActive
                          ? 'bg-blue-50 text-blue-700'
                          : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                      }`}
                    >
                      <span className="flex items-center gap-2.5 min-w-0">
                        <Icon
                          size={16}
                          className={`shrink-0 ${isActive ? 'text-blue-600' : 'text-slate-400'}`}
                        />
                        {(!collapsed || isMobile) && (
                          <span className="truncate">{item.label}</span>
                        )}
                      </span>
                      {(!collapsed || isMobile) && badgeCount > 0 && (
                        <span
                          className={`px-1.5 py-0.5 rounded-full text-[10px] font-semibold tabular-nums ${
                            item.id === 'human_approvals'
                              ? 'bg-amber-100 text-amber-800'
                              : 'bg-blue-100 text-blue-700'
                          }`}
                        >
                          {badgeCount}
                        </span>
                      )}
                    </button>
                    {(!collapsed || isMobile) && (
                      <button
                        type="button"
                        onClick={() => toggleFavorite(item.id)}
                        aria-label={isFav ? `Unpin ${item.label}` : `Pin ${item.label}`}
                        title={isFav ? 'Unpin' : 'Pin'}
                        className={`p-1 rounded transition-opacity ${
                          isFav
                            ? 'opacity-100 text-amber-500'
                            : 'opacity-0 group-hover/nav:opacity-100 focus:opacity-100 text-slate-300 hover:text-amber-500'
                        }`}
                      >
                        <Star size={11} className={isFav ? 'fill-amber-400' : ''} />
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
            )}
          </div>
          );
        })}
      </nav>

      {/* Locked Sidebar Footer */}
      <div className="p-3 border-t border-slate-200 bg-slate-50/80 shrink-0">
        {collapsed && !isMobile ? (
          <div
            className="flex items-center justify-center py-1 text-emerald-700"
            title="SAFE_MODE ACTIVE — Offline cybersecurity operations"
          >
            <Lock size={15} />
          </div>
        ) : (
          <div className="rounded-lg border border-emerald-200 bg-emerald-50/70 px-3 py-2">
            <div className="flex items-center gap-1.5 text-[11px] font-semibold text-emerald-800">
              <Lock size={12} className="text-emerald-700 shrink-0" />
              <span>SAFE_MODE ACTIVE</span>
            </div>
            <div className="text-[11px] text-emerald-700/90 mt-0.5">
              Offline cybersecurity operations
            </div>
          </div>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 transition-all duration-200 sticky top-0 h-screen ${
          collapsed ? 'w-[68px]' : 'w-[256px]'
        }`}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Mobile Sidebar Overlay */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-slate-900/30"
            onClick={() => setMobileMenuOpen(false)}
          />
          <aside className="relative z-10 w-[264px] h-full">{renderSidebarContent(true)}</aside>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 min-w-0 flex flex-col overflow-x-clip">
        {/* Global Top Header */}
        <header className="sticky top-0 z-30 h-14 bg-white/95 backdrop-blur border-b border-slate-200 px-3 lg:px-5 flex items-center justify-between gap-2 min-w-0">
          {/* Left: Mobile trigger + Breadcrumbs */}
          <div className="flex items-center gap-2 min-w-0">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden p-1.5 rounded-lg text-slate-600 hover:bg-slate-100 shrink-0"
            >
              <Menu size={18} />
            </button>

            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs min-w-0">
              <span className="font-medium text-slate-400 hidden xl:inline">TRINETRA</span>
              <ChevronRight size={13} className="text-slate-300 hidden xl:inline shrink-0" />
              <span className="text-slate-500 hidden xl:inline truncate">
                {activeBreadcrumbGroup}
              </span>
              <ChevronRight size={13} className="text-slate-300 hidden xl:inline shrink-0" />
              <span className="font-semibold text-slate-900 truncate">{activeNav.label}</span>
              {breadcrumbs.map((bc, idx) => (
                <React.Fragment key={idx}>
                  <ChevronRight size={13} className="text-slate-300 shrink-0" />
                  <span className="font-mono text-[11px] text-blue-700 bg-blue-50 px-1.5 py-0.5 rounded truncate">
                    {bc}
                  </span>
                </React.Fragment>
              ))}
            </nav>
          </div>

          {/* Right: Search + Global Indicators + Notifications */}
          <div className="flex items-center gap-2 shrink-0">
            {/* Global Search / Command Palette Trigger */}
            <button
              type="button"
              onClick={() => onOpenCommandPalette('')}
              className="hidden md:flex items-center justify-between gap-2 w-44 xl:w-64 px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50 hover:bg-white hover:border-slate-300 text-xs text-slate-500 transition-colors"
            >
              <span className="flex items-center gap-2 truncate">
                <Search size={13} className="text-slate-400 shrink-0" />
                <span className="truncate">Search modules, IPs, incidents...</span>
              </span>
              <kbd className="px-1.5 py-0.5 text-[10px] font-mono bg-white border border-slate-200 rounded text-slate-500">
                Ctrl+K
              </kbd>
            </button>

            <button
              type="button"
              onClick={() => onOpenCommandPalette('')}
              aria-label="Open command palette"
              className="md:hidden p-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
            >
              <Search size={15} />
            </button>

            {/* Global Replay Session Indicator */}
            <button
              type="button"
              onClick={() => onNavigate('traffic_replay')}
              title="Open Traffic Replay Studio"
              className={`hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-[11px] font-medium transition-colors ${replayTone}`}
            >
              <Radio
                size={12}
                className={replayState === 'RUNNING' ? 'animate-pulse text-emerald-600' : ''}
              />
              <span>Replay: {replayState}</span>
              {monitorStatus?.total_packets_received > 0 && (
                <span className="tabular-nums opacity-80">
                  ({monitorStatus.total_packets_received} pkts)
                </span>
              )}
            </button>

            {/* Backend & WebSocket Connectivity Indicator */}
            <button
              type="button"
              onClick={() => onNavigate('system_health')}
              title="View System Health"
              className="hidden sm:inline-flex items-center gap-2 px-2.5 py-1 rounded-lg border border-slate-200 bg-white hover:bg-slate-50 text-[11px] font-medium text-slate-700"
            >
              <span className="flex items-center gap-1.5">
                <span
                  className={`w-2 h-2 rounded-full ${
                    backendOnline ? 'bg-emerald-500' : 'bg-red-500'
                  }`}
                />
                <span>API</span>
              </span>
              <span className="text-slate-300">|</span>
              <span className="flex items-center gap-1.5">
                <span
                  className={`w-2 h-2 rounded-full ${
                    wsConnected ? 'bg-blue-500' : 'bg-slate-400'
                  }`}
                />
                <span>WS</span>
              </span>
            </button>

            {/* Operator Session Authorization Trigger */}
            <button
              type="button"
              onClick={() => setAuthModalOpen(true)}
              aria-label="Operator authorization settings"
              title={operatorAuthed ? 'Operator session authorized (click to manage/lock)' : 'Unlock local operator authorization for approvals, rollback, and RLM review'}
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-[11px] font-medium transition-colors ${
                operatorAuthed
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-700 hover:bg-emerald-100/70'
                  : 'bg-amber-50 border-amber-200 text-amber-800 hover:bg-amber-100/70'
              }`}
            >
              {operatorAuthed ? <Unlock size={12} /> : <KeyRound size={12} />}
              <span className="hidden xl:inline">{operatorAuthed ? 'Operator' : 'Unlock'}</span>
            </button>

            {/* Notification Drawer Button */}
            <button
              type="button"
              onClick={onOpenNotificationDrawer}
              aria-label="Open notifications drawer"
              className="relative p-2 rounded-lg border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 hover:text-slate-900 transition-colors"
            >
              <Bell size={16} />
              {unreadNotificationsCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[16px] h-4 px-1 rounded-full bg-blue-600 text-white text-[10px] font-semibold flex items-center justify-center tabular-nums">
                  {unreadNotificationsCount > 99 ? '99+' : unreadNotificationsCount}
                </span>
              )}
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">
          <div key={activePage} className="page-enter">
            {children}
          </div>
        </main>
      </div>

      {/* Local Operator Token Modal (Never embeds secret in JS bundle) */}
      {authModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/35 p-4" role="dialog" aria-modal="true" aria-label="Local Operator Authorization">
          <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-5 shadow-xl space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <div className="p-2 rounded-lg bg-blue-50 text-blue-600">
                  <KeyRound size={16} />
                </div>
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">Local Operator Authorization</h2>
                  <p className="text-[11px] text-slate-500">Required for approvals, simulation execute, rollback, and RLM review</p>
                </div>
              </div>
              <button type="button" onClick={() => setAuthModalOpen(false)} aria-label="Close authorization dialog" className="p-1 text-slate-400 hover:text-slate-700">
                <X size={16} />
              </button>
            </div>

            <div className="rounded-lg bg-slate-50 border border-slate-200 p-3 text-[11px] text-slate-600 space-y-1">
              <div>Token is stored strictly offline on host inside <code className="font-mono text-slate-800">artifacts/runtime_logs/.trinetra_operator_token</code> (or <code className="font-mono text-slate-800">TRINETRA_LOCAL_AUTH_TOKEN</code>).</div>
              <div>Stored only in browser <code className="font-mono">sessionStorage</code>; zero secrets bundled in frontend code.</div>
            </div>

            {authError && (
              <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
                {authError}
              </div>
            )}

            <form
              onSubmit={async (e) => {
                e.preventDefault();
                const ok = await unlockSession(tokenInput);
                if (ok) setTokenInput('');
              }}
              className="space-y-3"
            >
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1">Operator Session Token</label>
                <input
                  type="password"
                  value={tokenInput}
                  onChange={(e) => setTokenInput(e.target.value)}
                  placeholder="Paste TRINETRA local operator token..."
                  className="w-full px-3 py-2 text-xs font-mono rounded-lg border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
                  autoFocus
                />
              </div>
              <div className="flex items-center justify-between gap-2 pt-1">
                {operatorAuthed ? (
                  <button
                    type="button"
                    onClick={() => { lockSession(); setAuthModalOpen(false); }}
                    className="px-3 py-1.5 rounded-lg border border-red-200 bg-red-50 text-red-700 text-xs font-medium hover:bg-red-100"
                  >
                    Lock Session
                  </button>
                ) : <span />}
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setAuthModalOpen(false)}
                    className="px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-slate-700 text-xs font-medium hover:bg-slate-50"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={checking}
                    className="px-3.5 py-1.5 rounded-lg bg-blue-600 text-white text-xs font-medium hover:bg-blue-700 disabled:opacity-50"
                  >
                    {checking ? 'Verifying...' : 'Authorize Session'}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
