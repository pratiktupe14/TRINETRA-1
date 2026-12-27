import React, { createContext, useContext, useState, useEffect } from 'react';

const STORAGE_KEY = 'trinetra_ui_settings_v4';

const DEFAULT_SETTINGS = {
  theme: 'light', // Locked light-theme default
  safeMode: true, // Read-only enforced
  tableDensity: 'compact', // 'compact' | 'comfortable'
  chartAnimations: true,
  showGridlines: true,
  autoRefreshSeconds: 5,
  notificationsEnabled: true,
  highSeverityOnlyInDrawer: false,
  sidebarCollapsed: false,
};

const SettingsContext = createContext(null);

export function SettingsProvider({ children }) {
  const [settings, setSettings] = useState(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        return { ...DEFAULT_SETTINGS, ...JSON.parse(saved), theme: 'light', safeMode: true };
      }
    } catch {
      // ignore storage errors
    }
    return DEFAULT_SETTINGS;
  });

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...settings, theme: 'light', safeMode: true }));
    } catch {
      // ignore
    }
  }, [settings]);

  const updateSetting = (key, value) => {
    if (key === 'safeMode' || key === 'theme') return; // Enforce read-only SAFE_MODE & light theme
    setSettings((prev) => ({ ...prev, [key]: value }));
  };

  const resetSettings = () => setSettings(DEFAULT_SETTINGS);

  return (
    <SettingsContext.Provider value={{ settings, updateSetting, resetSettings }}>
      {children}
    </SettingsContext.Provider>
  );
}

export function useSettings() {
  const ctx = useContext(SettingsContext);
  if (!ctx) throw new Error('useSettings must be used inside SettingsProvider');
  return ctx;
}
