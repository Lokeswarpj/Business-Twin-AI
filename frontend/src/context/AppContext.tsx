import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import i18n from '../i18n';
import { apiFetch, setCsrfToken } from '../api/client';

export interface UserSummary {
  id: string;
  username: string;
  display_name: string;
  role: string;
}

export interface MerchantSummary {
  id: string;
  slug: string;
  name: string;
  category: string;
  city: string;
  operating_reserve_inr: number;
  monthly_fixed_cost_inr: number;
  last_synced_date: string | null;
  is_seeded_demo: boolean;
  active_scopes: string[];
}

export const CONSENT_SCOPE_META: {
  scope: string;
  label: string;
  purpose: string;
}[] = [
  {
    scope: 'sales_forecast',
    label: 'Sales & Cash Forecast',
    purpose: 'Dashboard KPIs, ML forecasting, and cash-flow projections',
  },
  {
    scope: 'expense_analysis',
    label: 'Expense & Net Profit',
    purpose: 'Reconciled expenses, net profit, and cash bridge calculations',
  },
  {
    scope: 'inventory_analysis',
    label: 'Inventory & SKU Reorder',
    purpose: 'SKU stock valuations, coverage days, and reorder alerts',
  },
  {
    scope: 'debt_simulation',
    label: 'Credit & What-If Simulator',
    purpose: 'Monte Carlo simulations, EMIs, Smart Credit, and stress tests',
  },
  {
    scope: 'partner_share',
    label: 'Partner Lender Handoff',
    purpose: 'Minimal-field simulated handoff preview & receipt (zero network)',
  },
];

interface AppContextValue {
  user: UserSummary | null;
  authChecked: boolean;
  merchants: MerchantSummary[];
  activeMerchantId: string;
  activeMerchant: MerchantSummary | null;
  aiEnabled: boolean;
  language: 'en' | 'hi' | 'kn';
  consentVersion: number;
  setActiveMerchantId: (id: string) => void;
  setAiEnabled: (v: boolean) => void;
  setLanguage: (lng: 'en' | 'hi' | 'kn') => void;
  refreshSession: () => Promise<void>;
  refreshMerchants: () => Promise<void>;
  toggleMerchantScope: (scope: string, currentlyGranted: boolean) => Promise<void>;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserSummary | null>(null);
  const [authChecked, setAuthChecked] = useState(false);
  const [merchants, setMerchants] = useState<MerchantSummary[]>([]);
  const [activeMerchantId, setActiveMerchantId] = useState<string>('lakshmi_kirana');
  const [aiEnabled, setAiEnabled] = useState<boolean>(true);
  const [language, setLangState] = useState<'en' | 'hi' | 'kn'>('en');
  const [consentVersion, setConsentVersion] = useState<number>(0);

  const setLanguage = useCallback((lng: 'en' | 'hi' | 'kn') => {
    setLangState(lng);
    void i18n.changeLanguage(lng);
  }, []);

  const refreshMerchants = useCallback(async () => {
    try {
      const data = await apiFetch<{ merchants: MerchantSummary[] }>('/api/merchants');
      setMerchants(data.merchants);
      if (data.merchants.length > 0) {
        setActiveMerchantId((prev) =>
          data.merchants.some((m) => m.id === prev) ? prev : data.merchants[0].id
        );
      }
      setConsentVersion((v) => v + 1);
    } catch {
      setMerchants([]);
    }
  }, []);

  const toggleMerchantScope = useCallback(
    async (scope: string, currentlyGranted: boolean) => {
      if (!activeMerchantId) return;
      if (currentlyGranted) {
        await apiFetch(`/api/merchants/${activeMerchantId}/consents/revoke`, {
          method: 'POST',
          body: JSON.stringify({ scope, notice_version: '1.0' }),
        });
      } else {
        await apiFetch(`/api/merchants/${activeMerchantId}/consents/grant`, {
          method: 'POST',
          body: JSON.stringify({
            scope,
            notice_version: '1.0',
            recipient:
              scope === 'partner_share' ? 'Sahyadri Microfin NBFC (Simulated)' : undefined,
          }),
        });
      }
      await refreshMerchants();
    },
    [activeMerchantId, refreshMerchants]
  );

  const refreshSession = useCallback(async () => {
    try {
      const data = await apiFetch<{
        authenticated: boolean;
        user: UserSummary | null;
        csrf_token: string | null;
      }>('/api/auth/session');
      setUser(data.user);
      setCsrfToken(data.csrf_token);
      if (data.authenticated) {
        await refreshMerchants();
      }
    } catch {
      setUser(null);
      setCsrfToken(null);
      setMerchants([]);
    } finally {
      setAuthChecked(true);
    }
  }, [refreshMerchants]);

  useEffect(() => {
    void refreshSession();
  }, [refreshSession]);

  const login = useCallback(
    async (username: string, password: string) => {
      const data = await apiFetch<{
        authenticated: boolean;
        user: UserSummary;
        csrf_token: string;
      }>('/api/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      });
      setUser(data.user);
      setCsrfToken(data.csrf_token);
      await refreshMerchants();
    },
    [refreshMerchants]
  );

  const logout = useCallback(async () => {
    try {
      await apiFetch('/api/auth/logout', { method: 'POST' });
    } finally {
      setUser(null);
      setCsrfToken(null);
      setMerchants([]);
    }
  }, []);

  const activeMerchant = merchants.find((m) => m.id === activeMerchantId) ?? null;

  return (
    <AppContext.Provider
      value={{
        user,
        authChecked,
        merchants,
        activeMerchantId,
        activeMerchant,
        aiEnabled,
        language,
        consentVersion,
        setActiveMerchantId,
        setAiEnabled,
        setLanguage,
        refreshSession,
        refreshMerchants,
        toggleMerchantScope,
        login,
        logout,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProvider');
  return ctx;
}

export function useOptionalApp() {
  return useContext(AppContext);
}
