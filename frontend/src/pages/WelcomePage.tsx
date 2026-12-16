import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import {
  ArrowRight,
  CheckCircle2,
  Lock,
  PlusCircle,
  Scale,
  Shield,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react';
import { apiFetch, apiUrl } from '../api/client';
import { useApp } from '../context/AppContext';
import { formatINR } from '../utils/format';

interface SamplePreview {
  merchant_id: string;
  name: string;
  category: string;
  city: string;
  notice: string;
  consent_status: Record<string, boolean>;
  example_capabilities: string[];
}

const PREVIEW_STORES = [
  { name: 'Lakshmi Kirana', category: 'Kirana', city: 'Bengaluru', reserve: '₹35,000' },
  { name: 'Namma Meals', category: 'Restaurant', city: 'Mysuru', reserve: '₹45,000' },
  { name: 'City Threads', category: 'Clothing', city: 'Bengaluru', reserve: '₹60,000' },
];

export function WelcomePage() {
  const { t } = useTranslation();
  const { user, login, merchants, activeMerchantId, setActiveMerchantId, refreshMerchants } = useApp();

  const [username, setUsername] = useState('demo_owner');
  const [password, setPassword] = useState('MelonwaveDemo!2026');
  const [authError, setAuthError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const [preview, setPreview] = useState<SamplePreview | null>(null);

  // Create new profile form
  const [newName, setNewName] = useState('');
  const [newCategory, setNewCategory] = useState<'kirana' | 'restaurant' | 'clothing'>('kirana');
  const [newCity, setNewCity] = useState('Bengaluru');
  const [newReserve, setNewReserve] = useState(25000);
  const [newFixedCost, setNewFixedCost] = useState(20000);
  const [newOpeningCash, setNewOpeningCash] = useState(60000);
  const [createMsg, setCreateMsg] = useState<string | null>(null);

  useEffect(() => {
    if (import.meta.env.MODE === 'test') return;
    fetch(apiUrl('/api/health')).catch(() => {});
  }, []);

  useEffect(() => {
    if (!user || !activeMerchantId) {
      setPreview(null);
      return;
    }
    apiFetch<SamplePreview>(`/api/merchants/${activeMerchantId}/sample-preview`)
      .then(setPreview)
      .catch(() => setPreview(null));
  }, [user, activeMerchantId]);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setAuthError(null);
    try {
      await login(username, password);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Login failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleQuickDemo = async () => {
    setBusy(true);
    setAuthError(null);
    try {
      await login('demo_owner', 'MelonwaveDemo!2026');
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Login failed.');
    } finally {
      setBusy(false);
    }
  };

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreateMsg(null);
    try {
      const res = await apiFetch<{ merchant: { id: string; name: string } }>('/api/merchants', {
        method: 'POST',
        body: JSON.stringify({
          name: newName,
          category: newCategory,
          city: newCity,
          operating_reserve_inr: Number(newReserve),
          monthly_fixed_cost_inr: Number(newFixedCost),
          opening_cash_inr: Number(newOpeningCash),
        }),
      });
      await refreshMerchants();
      setActiveMerchantId(res.merchant.id);
      setNewName('');
      setCreateMsg(`Created "${res.merchant.name}" with all optional consent scopes OFF by default.`);
    } catch (err) {
      setCreateMsg(err instanceof Error ? err.message : 'Failed to create merchant.');
    }
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-7xl px-4 sm:px-6">
        {/* ABOVE-THE-FOLD HERO + STORE STRIP (Fits cleanly on 1366x768 & 1440x900) */}
        <section className="pt-6 pb-8 lg:pt-8 lg:pb-10">
          <div className="grid items-center gap-8 lg:grid-cols-12">
            {/* Left Column (55%) */}
            <div className="lg:col-span-6 xl:col-span-6 space-y-5">
              <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3.5 py-1 text-xs font-medium text-slate-700 shadow-2xs">
                <span className="h-1.5 w-1.5 rounded-full bg-teal-600" />
                Paytm Build for India AI • Theme 3: Credit
              </div>

              <h1 className="font-display text-4xl sm:text-5xl xl:text-[54px] leading-[1.03] tracking-[-0.02em] text-slate-900">
                Simulate before you borrow. Protect your store&rsquo;s cash.
              </h1>

              <p className="max-w-xl text-sm sm:text-[15px] leading-relaxed text-slate-600">
                See whether a ₹50,000 restock loan actually beats self-funding — backed by
                server-enforced DPDP consent, integer-paise accounting, and 500-path Monte Carlo risk
                simulation.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleQuickDemo()}
                  className="inline-flex items-center gap-2 rounded-full bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 transition-colors disabled:opacity-50"
                >
                  {busy ? 'Opening Demo...' : 'Try Demo as Lakshmi Kirana'}
                  <ArrowRight className="h-4 w-4" />
                </button>
                <a
                  href="#demo-signin"
                  className="inline-flex items-center gap-2 rounded-full border border-slate-300 bg-white px-5 py-2.5 text-sm font-semibold text-slate-800 hover:bg-slate-50 transition-colors"
                >
                  Inspect DPDP Consent Gate
                </a>
              </div>

              <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 pt-1 text-xs font-medium text-slate-500">
                <span>Zero External AI Calls</span>
                <span className="text-slate-300">•</span>
                <span>OFF-by-Default Scopes</span>
                <span className="text-slate-300">•</span>
                <span>EN / HI / KN</span>
              </div>
            </div>

            {/* Right Column (45%) — Live Credit Simulation Preview Card */}
            <div className="lg:col-span-6 xl:col-span-6">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-4">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2 text-xs font-semibold text-slate-900">
                    <span className="h-2 w-2 rounded-full bg-teal-600" />
                    Live Credit Simulation Preview
                  </div>
                  <span className="font-mono-code rounded-md bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                    60d · 500 MC paths
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <div className="text-base font-bold text-slate-900 tabular-nums">
                      ₹50,000 Stock Loan
                    </div>
                    <div className="text-xs text-slate-500 tabular-nums">
                      EMI ₹8,727/mo · 23.61% APR
                    </div>
                  </div>
                  <div>
                    <div className="text-base font-bold text-teal-700 tabular-nums">
                      ₹0 Self-Funded Plan
                    </div>
                    <div className="text-xs text-slate-500">Internal cash + staggered stock</div>
                  </div>
                </div>

                {/* Clean Inline Sparkline Preview */}
                <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                  <svg
                    viewBox="0 0 420 138"
                    className="w-full h-32"
                    role="img"
                    aria-label="Illustrative cash trajectory comparison between self-funded plan and ₹50,000 loan"
                  >
                    {/* Subtle horizontal grid */}
                    <line x1="48" y1="22" x2="310" y2="22" stroke="#E2E8F0" strokeWidth="1" />
                    <line x1="48" y1="54" x2="310" y2="54" stroke="#E2E8F0" strokeWidth="1" />
                    <line x1="48" y1="86" x2="310" y2="86" stroke="#E2E8F0" strokeWidth="1" />
                    <line x1="48" y1="118" x2="310" y2="118" stroke="#CBD5E1" strokeWidth="1" />

                    {/* Y axis labels */}
                    <text x="6" y="25" fill="#64748B" fontSize="10">
                      ₹1.8L
                    </text>
                    <text x="6" y="57" fill="#64748B" fontSize="10">
                      ₹1.2L
                    </text>
                    <text x="6" y="89" fill="#64748B" fontSize="10">
                      ₹60K
                    </text>
                    <text x="16" y="121" fill="#64748B" fontSize="10">
                      ₹0
                    </text>

                    {/* Operating reserve dashed threshold */}
                    <line
                      x1="48"
                      y1="96"
                      x2="310"
                      y2="96"
                      stroke="#94A3B8"
                      strokeWidth="1.2"
                      strokeDasharray="4 4"
                    />
                    <text x="316" y="92" fill="#64748B" fontSize="9.5" fontWeight="600">
                      ₹35,000
                    </text>
                    <text x="316" y="103" fill="#64748B" fontSize="9">
                      Operating Reserve
                    </text>

                    {/* Teal Self-Funded Curve */}
                    <path
                      d="M 48 64 C 110 46, 175 68, 225 56 C 265 46, 288 38, 310 34"
                      fill="none"
                      stroke="#0D9488"
                      strokeWidth="2.4"
                    />
                    <text x="316" y="37" fill="#0F766E" fontSize="10" fontWeight="600">
                      ₹0 Self-Funded
                    </text>

                    {/* Navy Loan Outflow Dip */}
                    <path
                      d="M 48 64 C 110 74, 175 104, 230 98 C 270 93, 292 84, 310 79"
                      fill="none"
                      stroke="#0F172A"
                      strokeWidth="2"
                      strokeDasharray="5 4"
                    />
                    <text x="316" y="79" fill="#0F172A" fontSize="10" fontWeight="600">
                      ₹50,000 Loan
                    </text>

                    {/* X axis */}
                    <text x="48" y="132" fill="#64748B" fontSize="9.5">
                      Day 1
                    </text>
                    <text x="162" y="132" fill="#64748B" fontSize="9.5">
                      Day 30
                    </text>
                    <text x="278" y="132" fill="#64748B" fontSize="9.5">
                      Day 60
                    </text>
                  </svg>
                </div>

                {/* Emerald Optimizer Verdict */}
                <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs font-medium text-emerald-800">
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
                  <span className="tabular-nums">
                    Optimizer Verdict: ₹0 loan recommended • 0.0% breach risk • Saves ₹2,359 interest
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* 3 Compact Demo Store Strip — Still Visible Above the Fold */}
          <div id="demo-stores" className="mt-7 grid gap-3 sm:grid-cols-3">
            {PREVIEW_STORES.map((store) => (
              <div
                key={store.name}
                className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-2xs"
              >
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    {store.name} <span className="font-normal text-slate-400">·</span>{' '}
                    <span className="font-medium text-slate-600">{store.city}</span>
                  </div>
                  <div className="mt-1 flex items-center gap-2 text-[11px] text-slate-500">
                    <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-medium">
                      400 days history
                    </span>
                    <span className="rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 font-medium">
                      0/5 Consent
                    </span>
                  </div>
                </div>
                <div className="text-right">
                  <div className="text-[10px] font-medium uppercase tracking-wider text-slate-400">
                    Reserve
                  </div>
                  <div className="text-xs font-semibold text-slate-800 tabular-nums">
                    {store.reserve}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* BELOW THE FOLD 1: How It Works */}
        <section id="how-it-works" className="border-t border-slate-200 py-10">
          <div className="mb-6">
            <div className="text-xs font-semibold uppercase tracking-wider text-teal-700">
              Workflow Architecture
            </div>
            <h2 className="font-display mt-1 text-3xl text-slate-900">
              Three safeguards before a single rupee is borrowed
            </h2>
          </div>
          <div className="grid gap-4 md:grid-cols-3">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
              <div className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
                <Shield className="h-4 w-4" />
              </div>
              <div className="text-sm font-bold text-slate-900">1. Consent-Gated Digital Twin</div>
              <p className="text-xs leading-relaxed text-slate-600">
                All 5 processing scopes start OFF. Backend routes enforce DPDP Act 2023 consent
                and immediately purge derived state upon revocation.
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
              <div className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 text-white">
                <TrendingUp className="h-4 w-4" />
              </div>
              <div className="text-sm font-bold text-slate-900">2. Paired Monte Carlo What-If</div>
              <p className="text-xs leading-relaxed text-slate-600">
                Tests restock loans against a zero-action baseline across common random paths using
                integer-paise ledger mechanics and P10/P50/P90 quantile intervals.
              </p>
            </div>
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2">
              <div className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-white">
                <Scale className="h-4 w-4" />
              </div>
              <div className="text-sm font-bold text-slate-900">3. Unbiased Credit &amp; Mock KFS</div>
              <p className="text-xs leading-relaxed text-slate-600">
                Ranks self-funded and smaller-loan alternatives alongside simulated NBFC XIRR APR
                terms with zero commission bias.
              </p>
            </div>
          </div>
        </section>

        {/* BELOW THE FOLD 2: Local Demo Sign-In & Account Selector */}
        <section id="demo-signin" className="border-t border-slate-200 py-10">
          <div className="grid gap-6 md:grid-cols-2">
            <form
              onSubmit={handleLogin}
              className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs space-y-4"
            >
              <div className="flex items-center gap-2">
                <Lock className="h-5 w-5 text-slate-900" />
                <h2 className="font-display text-2xl text-slate-900">Local Demo Sign-In</h2>
              </div>
              <p className="text-xs text-slate-600">
                Uses real Argon2id password verification, HttpOnly session cookies, and CSRF
                protection (loopback HTTP dev mode only).
              </p>
              {authError && (
                <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                  {authError}
                </div>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700">Username</label>
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50/50 px-3 py-2 text-sm focus:bg-white focus:border-slate-400 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Password</label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  className="mt-1 w-full rounded-lg border border-slate-200 bg-slate-50/50 px-3 py-2 text-sm focus:bg-white focus:border-slate-400 focus:outline-none"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-full bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 transition-colors disabled:opacity-50"
              >
                {busy ? 'Signing in...' : 'Sign In to Prototype'}
              </button>
            </form>

            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs space-y-3">
              <h2 className="font-display text-2xl text-slate-900">
                Seeded Isolated Demo Accounts
              </h2>
              <p className="text-xs text-slate-600">
                Choose an account below to test merchant isolation and DPDP consent enforcement:
              </p>
              <div className="space-y-2.5 text-xs">
                <button
                  type="button"
                  onClick={() => {
                    setUsername('demo_owner');
                    setPassword('MelonwaveDemo!2026');
                  }}
                  className="w-full text-left rounded-xl border border-slate-200 p-3.5 hover:border-slate-900 hover:bg-slate-50 transition-colors"
                >
                  <div className="font-semibold text-slate-900">
                    demo_owner (Judge Flow: 3 Demo Stores)
                  </div>
                  <div className="mt-0.5 text-slate-600">
                    Owns Lakshmi Kirana, Namma Meals, City Threads. All optional scopes start OFF.
                  </div>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setUsername('demo_isolated');
                    setPassword('IsolatedDemo!2026');
                  }}
                  className="w-full text-left rounded-xl border border-slate-200 p-3.5 hover:border-slate-900 hover:bg-slate-50 transition-colors"
                >
                  <div className="font-semibold text-slate-900">
                    demo_isolated (Isolation Verification)
                  </div>
                  <div className="mt-0.5 text-slate-600">
                    Owns only Kaveri Groceries (Hubballi); blocked from Lakshmi Kirana.
                  </div>
                </button>
              </div>
            </div>
          </div>
        </section>

        {/* BELOW THE FOLD 3: Verified Proof Strip */}
        <section
          id="dpdp-proof"
          className="border-t border-slate-200 py-8 mb-6 flex flex-wrap items-center justify-between gap-4 text-xs text-slate-600"
        >
          <div className="flex flex-wrap items-center gap-6">
            <div>
              <span className="font-mono-code font-semibold text-slate-900">23.95%</span> vs{' '}
              <span className="font-mono-code text-slate-500">34.24%</span> WAPE (1-step holdout)
            </div>
            <div>
              <span className="font-semibold text-slate-900">60 MSMEs · 400 Days</span> Synthetic
              Ledger
            </div>
            <div className="inline-flex items-center gap-1.5 text-emerald-700 font-medium">
              <ShieldCheck className="h-4 w-4" />
              DPDP Act 2023 OFF-by-Default
            </div>
          </div>
          <div className="text-slate-400">
            Team Melonwave (Lokeswar PJ, Sumanth M, Sushma N)
          </div>
        </section>
      </div>
    );
  }

  // POST-LOGIN ONBOARDING WORKSPACE
  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs">
        <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700">
              <Shield className="h-3.5 w-3.5 text-teal-600" />
              Privacy-by-Design • Purpose-First Credit Simulator
            </span>
            <h1 className="font-display mt-3 text-3xl sm:text-4xl leading-tight text-slate-900">
              {t('appName')}
            </h1>
            <p className="mt-1 text-sm font-medium text-slate-700">{t('tagline')}</p>
            <p className="mt-1.5 max-w-2xl text-xs text-slate-500">
              Test stock purchases, working-capital borrowing, zero-loan alternatives, and adverse
              shocks on a merchant-specific financial digital twin using synthetic demo records.
            </p>
          </div>
          <div className="flex flex-wrap gap-2.5">
            <Link
              to="/privacy"
              className="inline-flex items-center gap-2 rounded-full bg-slate-900 px-5 py-2.5 text-xs font-semibold text-white hover:bg-slate-800 transition-colors"
            >
              Review &amp; Grant Consent <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-5 py-2.5 text-xs font-semibold text-slate-800 hover:bg-slate-50 transition-colors"
            >
              Open Dashboard
            </Link>
          </div>
        </div>
      </section>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Guided Pre-Consent Onboarding & Merchant Cards */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs space-y-4">
          <h2 className="font-display text-2xl text-slate-900">
            1. Select Demo Merchant &amp; Review Pre-Consent Preview
          </h2>
          <div className="grid gap-3 sm:grid-cols-3">
            {merchants.map((m) => {
              const selected = m.id === activeMerchantId;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setActiveMerchantId(m.id)}
                  className={`rounded-xl border p-3.5 text-left transition-all ${
                    selected
                      ? 'border-slate-900 bg-slate-50 ring-1 ring-slate-900'
                      : 'border-slate-200 hover:border-slate-300'
                  }`}
                >
                  <div className="font-semibold text-sm text-slate-900">{m.name}</div>
                  <div className="text-xs text-slate-500 capitalize">
                    {m.category} • {m.city}
                  </div>
                  <div className="mt-2 font-mono-code text-[11px] font-medium text-teal-700">
                    {m.active_scopes.length}/5 scopes granted
                  </div>
                </button>
              );
            })}
          </div>

          {preview && (
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4 space-y-2.5">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                Read-Only Sample Preview • {preview.name}
              </div>
              <p className="text-xs text-slate-700">{preview.notice}</p>
              <ul className="space-y-1.5 text-xs text-slate-600">
                {preview.example_capabilities.map((cap) => (
                  <li key={cap} className="flex items-center gap-2">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0" />
                    <span>{cap}</span>
                  </li>
                ))}
              </ul>
              <div className="pt-1 text-xs font-medium text-slate-600 tabular-nums">
                Active Reserve Target:{' '}
                <span className="font-semibold text-slate-900">
                  {formatINR(
                    merchants.find((m) => m.id === activeMerchantId)?.operating_reserve_inr
                  )}
                </span>
              </div>
            </div>
          )}
        </section>

        {/* Create New Profile (starts with all scopes OFF) */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-2xs space-y-4">
          <div className="flex items-center gap-2">
            <PlusCircle className="h-5 w-5 text-teal-600" />
            <h2 className="font-display text-2xl text-slate-900">
              2. Create New Synthetic Store Profile
            </h2>
          </div>
          <p className="text-xs text-slate-600">
            No personal identifiers (no PAN, Aadhaar, UPI PIN, or phone). All optional processing
            permissions start OFF.
          </p>
          {createMsg && (
            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
              {createMsg}
            </div>
          )}
          <form onSubmit={handleCreateProfile} className="grid gap-3 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700">Store Name</label>
              <input
                type="text"
                required
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                placeholder="e.g., Annapoorna Provision Store"
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Category</label>
              <select
                value={newCategory}
                onChange={(e) =>
                  setNewCategory(e.target.value as 'kirana' | 'restaurant' | 'clothing')
                }
                className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm"
              >
                <option value="kirana">Kirana</option>
                <option value="restaurant">Restaurant</option>
                <option value="clothing">Clothing</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">City</label>
              <input
                type="text"
                required
                value={newCity}
                onChange={(e) => setNewCity(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Opening Cash (INR)
              </label>
              <input
                type="number"
                min={0}
                value={newOpeningCash}
                onChange={(e) => setNewOpeningCash(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm tabular-nums"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Operating Reserve (INR)
              </label>
              <input
                type="number"
                min={0}
                value={newReserve}
                onChange={(e) => setNewReserve(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm tabular-nums"
              />
            </div>
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-slate-700">
                Monthly Fixed Costs (Rent + Wages, INR)
              </label>
              <input
                type="number"
                min={0}
                value={newFixedCost}
                onChange={(e) => setNewFixedCost(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-sm tabular-nums"
              />
            </div>
            <button
              type="submit"
              className="sm:col-span-2 rounded-full bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 transition-colors"
            >
              Create Profile (Consents OFF)
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
