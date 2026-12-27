import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { API_BASE } from '../utils/api';

const STORAGE_KEY = 'trinetra_operator_token';
const OperatorAuthContext = createContext(null);

export function OperatorAuthProvider({ children }) {
  const [token, setToken] = useState(() => {
    try {
      return typeof window !== 'undefined' ? window.sessionStorage.getItem(STORAGE_KEY) || '' : '';
    } catch {
      return '';
    }
  });
  const [verified, setVerified] = useState(() => Boolean(token));
  const [modalOpen, setModalOpen] = useState(false);
  const [authError, setAuthError] = useState('');
  const [checking, setChecking] = useState(false);

  const unlockSession = useCallback(async (rawToken) => {
    const candidate = String(rawToken || '').trim();
    if (!candidate) {
      setAuthError('Please enter your local TRINETRA operator token.');
      return false;
    }
    setChecking(true);
    setAuthError('');
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/operator-verify`, {
        method: 'POST',
        headers: { 'X-TRINETRA-Token': candidate },
      });
      if (!res.ok) {
        setAuthError('Invalid local operator token (HTTP 401). Check artifacts/runtime_logs/.trinetra_operator_token or TRINETRA_LOCAL_AUTH_TOKEN.');
        return false;
      }
      const authData = await res.json().catch(() => ({}));
      try {
        window.sessionStorage.setItem(STORAGE_KEY, candidate);
      } catch {
        // ignore storage restrictions
      }
      setToken(candidate);
      setVerified(true);
      setModalOpen(false);
      setAuthError('');
      try {
        window.dispatchEvent(
          new CustomEvent('trinetra:auth-unlocked', {
            detail: { wsTicket: authData?.ws_ticket || null },
          })
        );
      } catch {
        // ignore event dispatch edge cases
      }
      return true;
    } catch (err) {
      setAuthError(`Verification error: ${err.message || err}`);
      return false;
    } finally {
      setChecking(false);
    }
  }, []);

  const lockSession = useCallback(() => {
    try {
      window.sessionStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore
    }
    setToken('');
    setVerified(false);
    setAuthError('');
  }, []);

  useEffect(() => {
    const onAuthRequired = () => {
      setVerified(false);
      setModalOpen(true);
    };
    window.addEventListener('trinetra:auth-required', onAuthRequired);
    return () => window.removeEventListener('trinetra:auth-required', onAuthRequired);
  }, []);

  return (
    <OperatorAuthContext.Provider
      value={{
        hasToken: Boolean(token),
        verified,
        modalOpen,
        setModalOpen,
        authError,
        checking,
        unlockSession,
        lockSession,
      }}
    >
      {children}
    </OperatorAuthContext.Provider>
  );
}

export function useOperatorAuth() {
  return useContext(OperatorAuthContext) || {
    hasToken: false,
    verified: false,
    modalOpen: false,
    setModalOpen: () => {},
    authError: '',
    checking: false,
    unlockSession: async () => false,
    lockSession: () => {},
  };
}
