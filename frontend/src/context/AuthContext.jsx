import React, { createContext, useContext, useEffect, useState, useCallback } from 'react';
import { abortActiveRequests, apiRequest, setCsrfToken } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [adminInitialized, setAdminInitialized] = useState(true);

  const refreshSession = useCallback(async () => {
    try {
      const data = await apiRequest('/api/auth/session');
      setCsrfToken(data.csrfToken);
      setAdminInitialized(data.adminInitialized);
      setUser(data.authenticated ? data.user : null);
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshSession();
  }, [refreshSession]);

  const login = async (credentials) => {
    const data = await apiRequest('/api/auth/login', { method: 'POST', body: credentials });
    setCsrfToken(data.csrfToken);
    setUser(data.user);
    return data.user;
  };

  const setupAdmin = async (payload) => {
    const data = await apiRequest('/api/auth/admin/setup', { method: 'POST', body: payload });
    setCsrfToken(data.csrfToken);
    setAdminInitialized(true);
    setUser(data.user);
    return data.user;
  };

  const logout = async () => {
    abortActiveRequests();
    setUser(null);
    try {
      const res = await apiRequest('/api/auth/logout', { method: 'POST', skipAbort: true });
      if (res?.csrfToken) {
        setCsrfToken(res.csrfToken);
      }
    } catch {
      await refreshSession();
    }
  };

  return (
    <AuthContext.Provider value={{ user, setUser, loading, adminInitialized, login, setupAdmin, logout, refreshSession }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
