import { useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Download, Printer } from 'lucide-react';
import { apiFetch, apiUrl } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR, formatPct } from '../utils/format';

interface SavedScenario {
  id: string;
  name: string;
  purpose: string;
  model_version: string;
  created_at: string;
  result: {
    proposal: {
      expected_revenue_inr: number;
      expected_profit_inr: number;
      p50_end_cash_inr: number;
      prob_reserve_breach: number;
      loan_summary: { loan_amount_inr: number; monthly_emi_inr: number };
    };
  };
}

interface ModelMetricsResponse {
  ready: boolean;
  model_version?: string;
  algorithm?: string;
  disclaimer?: string;
  training_runtime_sec?: number;
  one_step_holdout?: {
    ml: { mae_inr: number; wape_pct: number; coverage_80_pct: number | null; n: number };
    seasonal_naive: { mae_inr: number; wape_pct: number; n: number };
    by_category: Record<
      string,
      {
        ml: { mae_inr: number; wape_pct: number; coverage_80_pct: number | null };
        seasonal_naive: { mae_inr: number; wape_pct: number };
      }
    >;
  };
  recursive_horizons?: Record<
    string,
    {
      ml: { mae_inr: number; wape_pct: number; coverage_80_pct: number | null };
      seasonal_naive: { mae_inr: number; wape_pct: number };
    }
  >;
}

export function ReportsPage() {
  const { activeMerchantId, user, consentVersion } = useApp();
  const [scenarios, setScenarios] = useState<SavedScenario[]>([]);
  const [metrics, setMetrics] = useState<ModelMetricsResponse | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    if (!user) return;
    apiFetch<ModelMetricsResponse>('/api/model/metrics')
      .then(setMetrics)
      .catch(() => setMetrics(null));

    if (!activeMerchantId) return;
    apiFetch<{ scenarios: SavedScenario[] }>(`/api/merchants/${activeMerchantId}/scenarios`)
      .then((res) => {
        setScenarios(res.scenarios);
        setError(null);
      })
      .catch((err) => {
        setError(err);
        setScenarios([]);
      });
  }, [activeMerchantId, user, consentVersion]);

  const categoryChart = metrics?.one_step_holdout?.by_category
    ? Object.entries(metrics.one_step_holdout.by_category).map(([cat, vals]) => ({
        category: cat,
        ml_wape: vals.ml.wape_pct,
        baseline_wape: vals.seasonal_naive.wape_pct,
      }))
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
            Decision Reports &amp; ML Methodology
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Export scenario decision reports (PDF / sanitized CSV) and inspect real chronological
            holdout metrics vs seasonal-naive baseline.
          </p>
        </div>
        <button
          type="button"
          onClick={() => window.print()}
          className="no-print inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 transition-colors"
        >
          <Printer className="h-3.5 w-3.5" /> Print Page
        </button>
      </div>

      {error ? <ConsentGateCard error={error} /> : null}

      {/* Saved Scenario Reports */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
        <h2 className="text-sm font-bold text-slate-900">Saved Scenario Decision Summaries</h2>
        {scenarios.length === 0 ? (
          <p className="text-xs text-slate-500">
            No saved scenarios for this merchant under current consent version. Save one from What-if
            Lab.
          </p>
        ) : (
          <div className="divide-y divide-slate-100">
            {scenarios.map((sc) => (
              <div
                key={sc.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
              >
                <div>
                  <div className="font-bold text-slate-900">{sc.name}</div>
                  <div className="text-slate-600">
                    Purpose: {sc.purpose} • Loan:{' '}
                    {formatINR(sc.result.proposal.loan_summary.loan_amount_inr)} • P50 End Cash:{' '}
                    {formatINR(sc.result.proposal.p50_end_cash_inr)} • Breach Risk:{' '}
                    {formatPct(sc.result.proposal.prob_reserve_breach)}
                  </div>
                </div>
                <div className="flex gap-2">
                  <a
                    href={apiUrl(`/api/merchants/${activeMerchantId}/reports/${sc.id}?format=pdf`)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-full bg-slate-900 px-3.5 py-1.5 font-semibold text-white hover:bg-slate-800 transition-colors"
                  >
                    <Download className="h-3.5 w-3.5" /> PDF
                  </a>
                  <a
                    href={apiUrl(`/api/merchants/${activeMerchantId}/reports/${sc.id}?format=csv`)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 font-semibold text-slate-800 hover:bg-slate-50 transition-colors"
                  >
                    <Download className="h-3.5 w-3.5" /> CSV
                  </a>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* ML Holdout Evaluation & Baseline Ablation */}
      {metrics?.ready && metrics.one_step_holdout && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Chronological Holdout Model Evaluation (
                <span className="font-mono-code">{metrics.model_version}</span>)
              </h2>
              <p className="text-xs text-slate-500">
                {metrics.algorithm} • Trained in {metrics.training_runtime_sec}s •{' '}
                {metrics.disclaimer}
              </p>
            </div>
            <div className="flex items-center gap-4 text-[11px] font-medium text-slate-600">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-xs bg-slate-900 inline-block" /> ML WAPE (%)
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-xs bg-teal-600 inline-block" /> Seasonal-Naive Baseline (%)
              </span>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3 text-xs tabular-nums">
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="text-slate-500">ML Holdout WAPE (1-step)</div>
              <div className="mt-1 text-xl font-bold text-teal-700">
                {metrics.one_step_holdout.ml.wape_pct}%
              </div>
              <div className="text-slate-600">MAE: {formatINR(metrics.one_step_holdout.ml.mae_inr)}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="text-slate-500">Seasonal-Naive Baseline WAPE</div>
              <div className="mt-1 text-xl font-bold text-slate-900">
                {metrics.one_step_holdout.seasonal_naive.wape_pct}%
              </div>
              <div className="text-slate-600">MAE: {formatINR(metrics.one_step_holdout.seasonal_naive.mae_inr)}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
              <div className="text-slate-500">Observed 80% PI Coverage</div>
              <div className="mt-1 text-xl font-bold text-slate-900">
                {metrics.one_step_holdout.ml.coverage_80_pct ?? '—'}%
              </div>
              <div className="text-slate-600">Holdout obs: {metrics.one_step_holdout.ml.n}</div>
            </div>
          </div>

          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categoryChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="category" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} unit="%" />
                <Tooltip />
                <Bar isAnimationActive={false} dataKey="ml_wape" name="ML WAPE (%)" fill="#0F172A" radius={[4, 4, 0, 0]} />
                <Bar isAnimationActive={false} dataKey="baseline_wape" name="Seasonal-Naive WAPE (%)" fill="#0D9488" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}
    </div>
  );
}
