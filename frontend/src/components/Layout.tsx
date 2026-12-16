import React, { useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  Activity,
  AlertTriangle,
  Bot,
  Calculator,
  ChevronDown,
  FileBarChart2,
  Home,
  LayoutDashboard,
  Layers,
  LogOut,
  Menu,
  Package,
  ShieldCheck,
  Sliders,
  X,
} from 'lucide-react';
import { CONSENT_SCOPE_META, useApp } from '../context/AppContext';

const NAV_GROUPS = [
  {
    label: 'MONITOR',
    items: [
      { to: '/', key: 'nav.welcome', icon: Home },
      { to: '/dashboard', key: 'nav.dashboard', icon: LayoutDashboard },
      { to: '/twin', key: 'nav.twin', icon: Layers },
      { to: '/cash-flow', key: 'nav.cashFlow', icon: Activity },
      { to: '/inventory', key: 'nav.inventory', icon: Package },
    ],
  },
  {
    label: 'DECIDE',
    items: [
      { to: '/what-if', key: 'nav.whatIf', icon: Sliders },
      { to: '/credit', key: 'nav.credit', icon: Calculator },
      { to: '/stress-tests', key: 'nav.stressTests', icon: AlertTriangle },
      { to: '/assistant', key: 'nav.assistant', icon: Bot },
    ],
  },
  {
    label: 'TRUST',
    items: [
      { to: '/privacy', key: 'nav.privacy', icon: ShieldCheck },
      { to: '/reports', key: 'nav.reports', icon: FileBarChart2 },
    ],
  },
];

const ALL_NAV_ITEMS = NAV_GROUPS.flatMap((g) => g.items);

function BrandLogoMark() {
  return (
    <svg aria-hidden="true" className="h-8 w-8 shrink-0" viewBox="0 0 36 36" fill="none">
      <rect width="36" height="36" rx="9" fill="#0F172A" />
      <rect x="8" y="10" width="8" height="16" rx="2" fill="#0D9488" />
      <rect x="20" y="10" width="8" height="16" rx="2" fill="#FFFFFF" />
    </svg>
  );
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();
  const location = useLocation();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [privacyOpen, setPrivacyOpen] = useState(false);
  const [busyScope, setBusyScope] = useState<string | null>(null);
  const {
    user,
    merchants,
    activeMerchantId,
    activeMerchant,
    setActiveMerchantId,
    aiEnabled,
    setAiEnabled,
    language,
    setLanguage,
    toggleMerchantScope,
    logout,
  } = useApp();

  const isPreLoginLanding = !user && location.pathname === '/';
  const currentNav = ALL_NAV_ITEMS.find((n) => n.to === location.pathname) || ALL_NAV_ITEMS[0];

  const handleToggleScope = async (scope: string, granted: boolean) => {
    setBusyScope(scope);
    try {
      await toggleMerchantScope(scope, granted);
    } finally {
      setBusyScope(null);
    }
  };

  const aiToggleButton = (
    <button
      type="button"
      onClick={() => setAiEnabled(!aiEnabled)}
      title="Toggle ML forecasting vs AI-off ablation baseline"
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
        aiEnabled
          ? 'border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100/70'
          : 'border-amber-200 bg-amber-50 text-amber-800 hover:bg-amber-100/70'
      }`}
    >
      <span
        className={`h-1.5 w-1.5 rounded-full ${aiEnabled ? 'bg-emerald-500' : 'bg-amber-500'}`}
      />
      <span>{aiEnabled ? t('common.aiOn') : t('common.aiOff')}</span>
    </button>
  );

  const languageSelect = (
    <select
      aria-label="Select language"
      value={language}
      onChange={(e) => setLanguage(e.target.value as 'en' | 'hi' | 'kn')}
      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:border-slate-300 focus:outline-none focus:ring-2 focus:ring-slate-900/10"
    >
      <option value="en">EN</option>
      <option value="hi">हिन्दी</option>
      <option value="kn">ಕನ್ನಡ</option>
    </select>
  );

  const navList = (
    <nav aria-label="Main navigation" className="space-y-5 px-3 py-4">
      {NAV_GROUPS.map((group) => (
        <div key={group.label}>
          <div className="px-3 pb-1.5 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
            {group.label}
          </div>
          <div className="space-y-0.5">
            {group.items.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors ${
                      isActive
                        ? 'bg-slate-900 text-white shadow-xs'
                        : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                    }`
                  }
                >
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{t(item.key)}</span>
                </NavLink>
              );
            })}
          </div>
        </div>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Persistent Non-Affiliation & Demo Data Disclaimer Strip */}
      <div className="no-print bg-slate-900 px-4 py-1.5 text-center text-[11px] font-medium tracking-wide text-slate-200">
        {t('demoBanner')}
      </div>

      {isPreLoginLanding ? (
        <>
          {/* Clean Single-Row Landing Header (64px) */}
          <header className="no-print border-b border-slate-200 bg-white">
            <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
              <div className="flex items-center gap-2.5">
                <button
                  type="button"
                  aria-label="Open navigation"
                  onClick={() => setMobileOpen(true)}
                  className="rounded-lg border border-slate-200 p-1.5 text-slate-700 md:hidden"
                >
                  <Menu className="h-4 w-4" />
                </button>
                <Link to="/" className="flex items-center gap-2.5">
                  <BrandLogoMark />
                  <span className="font-display text-2xl leading-none text-slate-900">
                    {t('appName')}
                  </span>
                </Link>
              </div>

              <nav
                aria-label="Landing sections"
                className="hidden md:flex items-center gap-7 text-[13px] font-medium text-slate-600"
              >
                <a href="#how-it-works" className="hover:text-slate-900 transition-colors">
                  How It Works
                </a>
                <a href="#demo-stores" className="hover:text-slate-900 transition-colors">
                  Demo Stores
                </a>
                <a href="#dpdp-proof" className="hover:text-slate-900 transition-colors">
                  DPDP &amp; ML Proof
                </a>
              </nav>

              <div className="flex items-center gap-2.5">
                <div className="hidden sm:block">{aiToggleButton}</div>
                {languageSelect}
                <a
                  href="#demo-signin"
                  className="inline-flex items-center rounded-full bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition-colors"
                >
                  Launch Live Demo
                </a>
              </div>
            </div>
          </header>

          {/* Mobile drawer available pre-login too */}
          {mobileOpen && (
            <div className="fixed inset-0 z-50 flex md:hidden">
              <div
                className="fixed inset-0 bg-slate-900/40"
                onClick={() => setMobileOpen(false)}
              />
              <div className="relative z-10 flex w-64 flex-col bg-white shadow-xl">
                <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
                  <span className="font-display text-xl text-slate-900">{t('appName')}</span>
                  <button
                    type="button"
                    aria-label="Close navigation"
                    onClick={() => setMobileOpen(false)}
                    className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>
                <div className="p-4 space-y-3 text-sm font-medium text-slate-700">
                  <a
                    href="#how-it-works"
                    onClick={() => setMobileOpen(false)}
                    className="block py-1.5"
                  >
                    How It Works
                  </a>
                  <a
                    href="#demo-stores"
                    onClick={() => setMobileOpen(false)}
                    className="block py-1.5"
                  >
                    Demo Stores
                  </a>
                  <a
                    href="#dpdp-proof"
                    onClick={() => setMobileOpen(false)}
                    className="block py-1.5"
                  >
                    DPDP &amp; ML Proof
                  </a>
                  <a
                    href="#demo-signin"
                    onClick={() => setMobileOpen(false)}
                    className="block py-1.5 font-semibold text-slate-900"
                  >
                    Launch Live Demo →
                  </a>
                </div>
              </div>
            </div>
          )}

          <main className="flex-1">{children}</main>
        </>
      ) : (
        <div className="flex flex-1 min-w-0">
          {/* Desktop 240px Left Sidebar */}
          <aside className="no-print hidden lg:flex lg:w-60 lg:flex-col border-r border-slate-200 bg-white">
            <div className="flex h-14 items-center gap-2.5 border-b border-slate-200 px-4">
              <BrandLogoMark />
              <div className="min-w-0">
                <div className="font-display truncate text-xl leading-none text-slate-900">
                  {t('appName')}
                </div>
                <div className="truncate text-[10px] font-medium text-slate-400">
                  Team Melonwave • Theme 3
                </div>
              </div>
            </div>
            <div className="flex-1 overflow-y-auto">{navList}</div>
            <div className="border-t border-slate-200 px-4 py-3 text-[11px] text-slate-400 font-mono-code">
              v1.0 • hgb-demand-v1.0
            </div>
          </aside>

          {/* Mobile Drawer */}
          {mobileOpen && (
            <div className="fixed inset-0 z-50 flex lg:hidden">
              <div
                className="fixed inset-0 bg-slate-900/40"
                onClick={() => setMobileOpen(false)}
              />
              <div className="relative z-10 flex w-64 flex-col bg-white shadow-xl">
                <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
                  <span className="font-display text-xl text-slate-900">{t('appName')}</span>
                  <button
                    type="button"
                    aria-label="Close navigation"
                    onClick={() => setMobileOpen(false)}
                    className="rounded-lg p-1.5 text-slate-600 hover:bg-slate-100"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>
                <div className="flex-1 overflow-y-auto">{navList}</div>
              </div>
            </div>
          )}

          {/* Workspace Main Column */}
          <div className="flex flex-1 flex-col min-w-0">
            <header className="no-print border-b border-slate-200 bg-white px-4 sm:px-6">
              <div className="mx-auto flex min-h-14 max-w-7xl flex-wrap items-center justify-between gap-3 py-2">
                <div className="flex items-center gap-2.5">
                  <button
                    type="button"
                    aria-label="Open navigation"
                    onClick={() => setMobileOpen(true)}
                    className="rounded-lg border border-slate-200 p-1.5 text-slate-700 lg:hidden"
                  >
                    <Menu className="h-4 w-4" />
                  </button>
                  <nav aria-label="Breadcrumb" className="text-xs text-slate-500">
                    <Link to="/" className="hover:text-slate-900 font-medium">
                      {t('appName')}
                    </Link>
                    <span className="mx-1.5 text-slate-300">/</span>
                    <span className="font-semibold text-slate-900">{t(currentNav.key)}</span>
                  </nav>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {user && merchants.length > 0 && (
                    <label className="flex items-center gap-1.5 text-xs">
                      <span className="hidden sm:inline text-slate-500">
                        {t('common.merchantProfile')}:
                      </span>
                      <select
                        aria-label="Select merchant profile"
                        value={activeMerchantId}
                        onChange={(e) => setActiveMerchantId(e.target.value)}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 hover:border-slate-300"
                      >
                        {merchants.map((m) => (
                          <option key={m.id} value={m.id}>
                            {m.name} ({m.category})
                          </option>
                        ))}
                      </select>
                    </label>
                  )}

                  {/* Quick In-UI Unbundled Privacy Controls Popover */}
                  {user && activeMerchant && (
                    <div className="relative">
                      <button
                        type="button"
                        aria-expanded={privacyOpen}
                        aria-label="Toggle privacy consent controls"
                        onClick={() => setPrivacyOpen((o) => !o)}
                        className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition-colors tabular-nums ${
                          activeMerchant.active_scopes.length > 0
                            ? 'border-teal-200 bg-teal-50 text-teal-900 hover:bg-teal-100/70'
                            : 'border-amber-200 bg-amber-50 text-amber-900 hover:bg-amber-100/70'
                        }`}
                      >
                        <ShieldCheck className="h-3.5 w-3.5 shrink-0" />
                        <span>Privacy: {activeMerchant.active_scopes.length}/5</span>
                        <ChevronDown className="h-3 w-3 opacity-70" />
                      </button>

                      {privacyOpen && (
                        <>
                          <div
                            className="fixed inset-0 z-30"
                            onClick={() => setPrivacyOpen(false)}
                          />
                          <div className="absolute right-0 z-40 mt-2 w-80 rounded-2xl border border-slate-200 bg-white p-4 shadow-lg">
                            <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                              <div>
                                <div className="text-xs font-bold text-slate-900">
                                  DPDP Unbundled Consent
                                </div>
                                <div className="text-[11px] text-slate-500">
                                  {activeMerchant.name} • Server-enforced
                                </div>
                              </div>
                              <button
                                type="button"
                                aria-label="Close privacy controls"
                                onClick={() => setPrivacyOpen(false)}
                                className="rounded-md p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
                              >
                                <X className="h-3.5 w-3.5" />
                              </button>
                            </div>

                            <div className="divide-y divide-slate-100 py-1">
                              {CONSENT_SCOPE_META.map((item) => {
                                const granted = activeMerchant.active_scopes.includes(item.scope);
                                const isBusy = busyScope === item.scope;
                                return (
                                  <div
                                    key={item.scope}
                                    className="flex items-center justify-between gap-3 py-2.5"
                                  >
                                    <div className="min-w-0">
                                      <div className="text-xs font-semibold text-slate-900">
                                        {item.label}
                                      </div>
                                      <div className="font-mono-code text-[10px] text-slate-500 truncate">
                                        {item.scope}
                                      </div>
                                      <div className="text-[10px] leading-snug text-slate-500">
                                        {item.purpose}
                                      </div>
                                    </div>
                                    <button
                                      type="button"
                                      role="switch"
                                      aria-checked={granted}
                                      aria-label={`Toggle ${item.scope} consent`}
                                      disabled={isBusy}
                                      onClick={() => void handleToggleScope(item.scope, granted)}
                                      className={`relative inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full transition-colors disabled:opacity-50 ${
                                        granted ? 'bg-emerald-600' : 'bg-slate-300'
                                      }`}
                                    >
                                      <span
                                        className={`inline-block h-3.5 w-3.5 transform rounded-full bg-white shadow-xs transition-transform ${
                                          granted ? 'translate-x-4.5' : 'translate-x-1'
                                        }`}
                                      />
                                    </button>
                                  </div>
                                );
                              })}
                            </div>

                            <div className="border-t border-slate-100 pt-2.5 flex items-center justify-between text-[11px]">
                              <span className="text-slate-400">Off by default</span>
                              <Link
                                to="/privacy"
                                onClick={() => setPrivacyOpen(false)}
                                className="font-semibold text-slate-900 hover:text-teal-700"
                              >
                                Full Privacy Centre →
                              </Link>
                            </div>
                          </div>
                        </>
                      )}
                    </div>
                  )}

                  {aiToggleButton}
                  {languageSelect}

                  {user && (
                    <button
                      type="button"
                      onClick={() => void logout()}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      <span className="hidden sm:inline">{t('common.logout')}</span>
                    </button>
                  )}
                </div>
              </div>
            </header>

            <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">{children}</main>
          </div>
        </div>
      )}
    </div>
  );
}
