import { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR } from '../utils/format';

interface ForecastResponse {
  merchant_id: string;
  as_of_date: string;
  horizon_days: number;
  ai_enabled: boolean;
  mode: string;
  abstained: boolean;
  abstain_reason?: string;
  model_version: string;
  days_observed: number;
  uncertainty_level: string;
  drift_monitor: {
    recent_7d_vs_prior_7d_wape_pct: number | null;
    status: string;
  };
  ablation_note: string | null;
  conditional_disclaimer: string;
  summary: {
    total_p50_revenue_inr: number;
    total_p10_revenue_inr: number;
    total_p90_revenue_inr: number;
    total_expected_expense_inr: number;
  };
  series: {
    date: string;
    p10_revenue_inr: number;
    p50_revenue_inr: number;
    p90_revenue_inr: number;
    expected_cogs_inr: number;
    expected_expense_inr: number;
  }[];
}

export function CashFlowPage() {
  const { activeMerchantId, aiEnabled, user, consentVersion } = useApp();
  const [horizon, setHorizon] = useState<7 | 30 | 60 | 90>(30);
  const [data, setData] = useState<ForecastResponse | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user || !activeMerchantId) return;
    setLoading(true);
    setError(null);
    apiFetch<ForecastResponse>(
      `/api/merchants/${activeMerchantId}/forecast?horizon=${horizon}&ai_enabled=${String(aiEnabled)}`
    )
      .then(setData)
      .catch((err) => {
        setError(err);
        setData(null);
      })
      .finally(() => setLoading(false));
  }, [activeMerchantId, aiEnabled, horizon, user, consentVersion]);

  if (loading) return <div className="p-6 text-sm text-slate-600">Loading forecast...</div>;
  if (error) return <ConsentGateCard error={error} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
            Cash Flow &amp; Demand Forecast
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Model: <span className="font-mono-code text-slate-700">{data.model_version}</span> •{' '}
            {data.uncertainty_level} • Drift: {data.drift_monitor.status} (
            {data.drift_monitor.recent_7d_vs_prior_7d_wape_pct ?? '—'}% recent variance)
          </p>
        </div>
        <div className="flex gap-1.5">
          {([7, 30, 60, 90] as const).map((h) => (
            <button
              key={h}
              type="button"
              onClick={() => setHorizon(h)}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold border transition-colors ${
                horizon === h
                  ? 'bg-slate-900 text-white border-slate-900'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              {h} Days
            </button>
          ))}
        </div>
      </div>

      {data.abstained ? (
        <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
          {data.abstain_reason}
        </div>
      ) : (
        <>
          {data.ablation_note && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              {data.ablation_note}
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Expected Revenue (P50)</div>
              <div className="mt-1 text-lg font-bold">{formatINR(data.summary.total_p50_revenue_inr)}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Downside (P10)</div>
              <div className="mt-1 text-lg font-bold">{formatINR(data.summary.total_p10_revenue_inr)}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Upside (P90)</div>
              <div className="mt-1 text-lg font-bold">{formatINR(data.summary.total_p90_revenue_inr)}</div>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-4">
              <div className="text-xs text-slate-500">Projected OpEx + Fixed</div>
              <div className="mt-1 text-lg font-bold">{formatINR(data.summary.total_expected_expense_inr)}</div>
            </div>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900 mb-3">
              {horizon}-Day Daily Revenue Prediction Interval (INR)
            </h2>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={data.series.map((r) => ({ ...r, shortDate: r.date.slice(5) }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="shortDate" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Area isAnimationActive={false} type="monotone" dataKey="p90_revenue_inr" name="P90 (INR)" stroke="#99F6E4" fill="#CCFBF1" />
                  <Area isAnimationActive={false} type="monotone" dataKey="p50_revenue_inr" name="P50 (INR)" stroke="#0D9488" fill="none" strokeWidth={2} />
                  <Area isAnimationActive={false} type="monotone" dataKey="p10_revenue_inr" name="P10 (INR)" stroke="#0F172A" fill="none" strokeDasharray="3 3" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
            <p className="mt-2 text-[11px] text-slate-500">{data.conditional_disclaimer}</p>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
            <h2 className="text-sm font-bold text-slate-900 mb-2">Daily Forecast Table (first 14 days)</h2>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-left text-slate-500">
                  <th className="py-1.5">Date</th>
                  <th className="py-1.5 text-right">P10 Rev</th>
                  <th className="py-1.5 text-right">P50 Rev</th>
                  <th className="py-1.5 text-right">P90 Rev</th>
                  <th className="py-1.5 text-right">Est. COGS</th>
                  <th className="py-1.5 text-right">Est. Expense</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.series.slice(0, 14).map((r) => (
                  <tr key={r.date}>
                    <td className="py-1.5">{r.date}</td>
                    <td className="py-1.5 text-right">{formatINR(r.p10_revenue_inr)}</td>
                    <td className="py-1.5 text-right font-semibold">{formatINR(r.p50_revenue_inr)}</td>
                    <td className="py-1.5 text-right">{formatINR(r.p90_revenue_inr)}</td>
                    <td className="py-1.5 text-right">{formatINR(r.expected_cogs_inr)}</td>
                    <td className="py-1.5 text-right">{formatINR(r.expected_expense_inr)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
