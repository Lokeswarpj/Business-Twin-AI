import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { AlertTriangle, ArrowUpRight, CalendarClock, ShieldCheck } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR } from '../utils/format';

interface DashboardData {
  merchant_id: string;
  name: string;
  category: string;
  city: string;
  as_of_date: string;
  last_synced_date: string | null;
  abstained?: boolean;
  abstain_reason?: string;
  kpis: {
    window_days: number;
    revenue_inr: number;
    cogs_inr: number;
    expenses_inr: number | null;
    net_profit_inr: number | null;
    closing_cash_inr: number;
    operating_reserve_inr: number;
    inventory_value_inr: number | null;
    outstanding_debt_inr: number | null;
    reserve_alert: boolean;
  };
  missing_optional_scopes: string[];
  next_repayment: {
    due_date: string;
    emi_inr: number;
    principal_inr: number;
    interest_inr: number;
  } | null;
  health_disclaimer: string;
  health_indicators: { label: string; value: string; status: string; rule: string }[];
  channel_mix: { channel: string; revenue_inr: number }[];
  data_completeness: {
    days_observed: number;
    status: string;
    partial_qr_disclaimer: string;
  };
  series: {
    date: string;
    revenue_inr: number;
    expenses_inr: number | null;
    closing_cash_inr: number;
  }[];
}

interface ForecastSummary {
  ai_enabled: boolean;
  mode: string;
  model_version: string;
  abstained: boolean;
  ablation_note: string | null;
  series: {
    date: string;
    p10_revenue_inr: number;
    p50_revenue_inr: number;
    p90_revenue_inr: number;
  }[];
}

export function DashboardPage() {
  const { activeMerchantId, aiEnabled, user, consentVersion } = useApp();
  const [data, setData] = useState<DashboardData | null>(null);
  const [forecast, setForecast] = useState<ForecastSummary | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!user || !activeMerchantId) return;
    setLoading(true);
    setError(null);
    apiFetch<DashboardData>(`/api/merchants/${activeMerchantId}/dashboard?days=30`)
      .then((d) => {
        setData(d);
        setLoading(false);
        apiFetch<ForecastSummary>(
          `/api/merchants/${activeMerchantId}/forecast?horizon=30&ai_enabled=${String(aiEnabled)}`
        )
          .then(setForecast)
          .catch(() => setForecast(null));
      })
      .catch((err) => {
        setError(err);
        setData(null);
        setLoading(false);
      });
  }, [activeMerchantId, aiEnabled, user, consentVersion]);

  if (!user) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm">
        Please <Link to="/" className="text-sky-700 font-semibold underline">sign in</Link> first.
      </div>
    );
  }
  if (loading) return <div className="p-6 text-sm text-slate-600">Loading merchant dashboard...</div>;
  if (error) return <ConsentGateCard error={error} />;
  if (!data) return null;

  const combinedChart = [
    ...data.series.slice(-14).map((s) => ({
      date: s.date.slice(5),
      actual_rev: s.revenue_inr,
      forecast_p50: null as number | null,
      forecast_p10: null as number | null,
      forecast_p90: null as number | null,
    })),
    ...(forecast?.series.slice(0, 14).map((f) => ({
      date: f.date.slice(5),
      actual_rev: null as number | null,
      forecast_p50: f.p50_revenue_inr,
      forecast_p10: f.p10_revenue_inr,
      forecast_p90: f.p90_revenue_inr,
    })) || []),
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
            {data.name} — Business Overview
          </h1>
          <p className="text-xs text-slate-500 capitalize">
            {data.category} • {data.city} • As of {data.as_of_date} • History:{' '}
            {data.data_completeness.days_observed} days ({data.data_completeness.status})
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/what-if"
            className="inline-flex items-center rounded-full bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition-colors"
          >
            + Simulate Stock / Loan
          </Link>
          <Link
            to="/credit"
            className="inline-flex items-center rounded-full border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50 transition-colors"
          >
            Smart Credit Compare
          </Link>
        </div>
      </div>

      {data.kpis.reserve_alert && (
        <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          <AlertTriangle className="h-5 w-5 text-amber-700 shrink-0" />
          <span className="tabular-nums">
            Cash alert: Closing cash ({formatINR(data.kpis.closing_cash_inr)}) is below your
            configured operating reserve ({formatINR(data.kpis.operating_reserve_inr)}).
          </span>
        </div>
      )}

      {forecast?.ablation_note && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
          <strong>Ablation / Mode Notice:</strong> {forecast.ablation_note}
        </div>
      )}

      {/* Clickable KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Link
          to="/twin"
          className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs hover:border-slate-400 transition-colors"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>30d Realized Revenue</span>
            <ArrowUpRight className="h-3.5 w-3.5 text-slate-400" />
          </div>
          <div className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
            {formatINR(data.kpis.revenue_inr)}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 tabular-nums">
            COGS: {formatINR(data.kpis.cogs_inr)}
          </div>
        </Link>

        <Link
          to="/cash-flow"
          className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs hover:border-slate-400 transition-colors"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Closing Cash Balance</span>
            <ArrowUpRight className="h-3.5 w-3.5 text-slate-400" />
          </div>
          <div className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
            {formatINR(data.kpis.closing_cash_inr)}
          </div>
          <div className="mt-1.5 flex items-center gap-2 text-[11px] text-slate-500 tabular-nums">
            <span className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
              {data.kpis.operating_reserve_inr > 0
                ? `${(data.kpis.closing_cash_inr / data.kpis.operating_reserve_inr).toFixed(2)}x Reserve`
                : 'Reserve OK'}
            </span>
            <span>Target: {formatINR(data.kpis.operating_reserve_inr)}</span>
          </div>
        </Link>

        <Link
          to="/inventory"
          className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs hover:border-slate-400 transition-colors"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Inventory Asset Value</span>
            <ArrowUpRight className="h-3.5 w-3.5 text-slate-400" />
          </div>
          <div className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
            {data.kpis.inventory_value_inr !== null
              ? formatINR(data.kpis.inventory_value_inr)
              : 'Scope OFF'}
          </div>
          <div className="mt-1 text-[11px] text-slate-500">
            {data.kpis.inventory_value_inr !== null
              ? 'Weighted-average cost basis'
              : 'Grant inventory_analysis to view'}
          </div>
        </Link>

        <Link
          to="/credit"
          className="rounded-xl border border-slate-200 bg-white p-4 shadow-2xs hover:border-slate-400 transition-colors"
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Outstanding Debt &amp; 30d Profit</span>
            <ArrowUpRight className="h-3.5 w-3.5 text-slate-400" />
          </div>
          <div className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
            {data.kpis.outstanding_debt_inr !== null
              ? formatINR(data.kpis.outstanding_debt_inr)
              : 'Scope OFF'}
          </div>
          <div className="mt-1 text-[11px] text-slate-500 tabular-nums">
            Net profit (30d):{' '}
            {data.kpis.net_profit_inr !== null
              ? formatINR(data.kpis.net_profit_inr)
              : 'expense_analysis OFF'}
          </div>
        </Link>
      </div>

      {/* Actual vs Forecast Chart (65%) + Health & Next EMI (35%) */}
      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
          <div className="flex flex-wrap items-start justify-between gap-3 mb-4">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Recent Actual Revenue vs 14-Day Conditional Forecast
              </h2>
              <p className="text-xs text-slate-500">
                Model:{' '}
                <span className="font-mono-code text-slate-700">
                  {forecast?.model_version || 'consent-pending'}
                </span>{' '}
                • Band: P10 to P90 (80% interval)
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-3 text-[11px] font-medium text-slate-600">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-3.5 bg-slate-900 inline-block" /> Actual
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-0.5 w-3.5 border-t-2 border-dashed border-teal-600 inline-block" />{' '}
                ML P50
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-3.5 rounded-xs bg-teal-100 border border-teal-300 inline-block" />{' '}
                P10–P90
              </span>
            </div>
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={combinedChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#64748B' }} />
                <YAxis tick={{ fontSize: 11, fill: '#64748B' }} />
                <Tooltip />
                <Area
                  isAnimationActive={false}
                  type="monotone"
                  dataKey="actual_rev"
                  name="Actual Revenue (INR)"
                  stroke="#0F172A"
                  fill="#F1F5F9"
                  strokeWidth={2}
                />
                <Area
                  isAnimationActive={false}
                  type="monotone"
                  dataKey="forecast_p90"
                  name="Forecast P90 (INR)"
                  stroke="#99F6E4"
                  fill="#CCFBF1"
                />
                <Area
                  isAnimationActive={false}
                  type="monotone"
                  dataKey="forecast_p50"
                  name="Forecast P50 (INR)"
                  stroke="#0D9488"
                  fill="none"
                  strokeDasharray="4 3"
                  strokeWidth={2}
                />
                <Area
                  isAnimationActive={false}
                  type="monotone"
                  dataKey="forecast_p10"
                  name="Forecast P10 (INR)"
                  stroke="#5EEAD4"
                  fill="none"
                  strokeDasharray="3 3"
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-2.5 text-[11px] text-slate-500">
            {data.data_completeness.partial_qr_disclaimer}
          </p>
        </div>

        {/* Rule-Based Health & Next Repayment */}
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs space-y-3">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-teal-600" />
              <h2 className="text-sm font-bold text-slate-900">Business Health Indicators</h2>
            </div>
            <p className="text-[11px] text-slate-500">{data.health_disclaimer}</p>
            <div className="divide-y divide-slate-100">
              {data.health_indicators.map((ind) => (
                <div key={ind.label} className="py-2.5 first:pt-1 last:pb-0 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-slate-700">{ind.label}</span>
                    <div className="flex items-center gap-1.5">
                      <span className="font-bold text-slate-900 tabular-nums">{ind.value}</span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                          ind.status === 'healthy'
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                            : ind.status === 'watch'
                            ? 'border-amber-200 bg-amber-50 text-amber-800'
                            : 'border-rose-200 bg-rose-50 text-rose-700'
                        }`}
                      >
                        {ind.status === 'healthy'
                          ? 'Safe'
                          : ind.status === 'watch'
                          ? 'Tight'
                          : 'Alert'}
                      </span>
                    </div>
                  </div>
                  <div className="mt-0.5 text-[11px] text-slate-500">{ind.rule}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <CalendarClock className="h-4 w-4 text-teal-600" />
                <span>Next Scheduled EMI</span>
              </div>
              {data.next_repayment && (
                <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 tabular-nums">
                  Due {data.next_repayment.due_date}
                </span>
              )}
            </div>
            {data.next_repayment ? (
              <div className="mt-2.5 text-xs space-y-1 tabular-nums">
                <div className="text-2xl font-bold text-slate-900">
                  {formatINR(data.next_repayment.emi_inr)}
                </div>
                <div className="text-slate-500">
                  Principal {formatINR(data.next_repayment.principal_inr)} • Interest{' '}
                  {formatINR(data.next_repayment.interest_inr)}
                </div>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500">
                No scheduled EMI visible (either debt-free or debt_simulation consent OFF).
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
