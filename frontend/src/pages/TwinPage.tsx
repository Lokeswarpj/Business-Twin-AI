import React, { useCallback, useEffect, useState } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { RefreshCw } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR } from '../utils/format';

interface TwinResponse {
  merchant: {
    id: string;
    name: string;
    category: string;
    city: string;
    operating_reserve_inr: number;
    monthly_fixed_cost_inr: number;
    last_synced_date: string | null;
  };
  current_state: {
    as_of_date: string;
    closing_cash_inr: number;
    inventory_value_inr: number;
    outstanding_debt_inr: number;
    sku_count: number;
  };
  cash_bridge: {
    period_start: string;
    period_end: string;
    opening_cash_inr: number;
    collected_sales_inr: number;
    loan_disbursements_inr: number;
    supplier_payments_inr: number;
    operating_expenses_inr: number;
    principal_repayments_inr: number;
    interest_paid_inr: number;
    paid_fees_inr: number;
    closing_cash_inr: number;
  };
  channel_coverage: { channel: string; records: number; units: number; revenue_inr: number }[];
  expense_breakdown: { category: string; amount_inr: number }[];
  accounting_notes: string[];
  daily_series: { date: string; revenue_inr: number; expenses_inr: number; net_profit_inr: number }[];
}

export function TwinPage() {
  const { activeMerchantId, refreshMerchants, user, consentVersion } = useApp();
  const [twin, setTwin] = useState<TwinResponse | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [reserveInput, setReserveInput] = useState(0);
  const [fixedInput, setFixedInput] = useState(0);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);

  const loadTwin = useCallback(() => {
    if (!user || !activeMerchantId) return;
    setLoading(true);
    setError(null);
    apiFetch<TwinResponse>(`/api/merchants/${activeMerchantId}/twin?window_days=30`)
      .then((res) => {
        setTwin(res);
        setReserveInput(res.merchant.operating_reserve_inr);
        setFixedInput(res.merchant.monthly_fixed_cost_inr);
      })
      .catch((err) => {
        setError(err);
        setTwin(null);
      })
      .finally(() => setLoading(false));
  }, [activeMerchantId, user, consentVersion]);

  useEffect(() => {
    loadTwin();
  }, [loadTwin]);

  const handleUpdateAssumptions = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveMsg(null);
    try {
      await apiFetch(`/api/merchants/${activeMerchantId}/profile`, {
        method: 'PATCH',
        body: JSON.stringify({
          operating_reserve_inr: Number(reserveInput),
          monthly_fixed_cost_inr: Number(fixedInput),
        }),
      });
      await refreshMerchants();
      loadTwin();
      setSaveMsg('Updated digital twin reserve & fixed-cost assumptions.');
    } catch (err) {
      setSaveMsg(err instanceof Error ? err.message : 'Update failed.');
    }
  };

  if (loading) return <div className="p-6 text-sm text-slate-600">Loading digital twin...</div>;
  if (error) return <ConsentGateCard error={error} />;
  if (!twin) return null;

  const b = twin.cash_bridge;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
            {twin.merchant.name} — Financial Digital Twin
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Last synchronized: {twin.merchant.last_synced_date} • Accounting bridge ({b.period_start}{' '}
            to {b.period_end})
          </p>
        </div>
        <button
          type="button"
          onClick={loadTwin}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Recompute / Refresh
        </button>
      </div>

      {/* Cash Bridge Table */}
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-bold text-slate-900 mb-3">
            30-Day Reconciled Cash Bridge
          </h2>
          <dl className="divide-y divide-slate-100 text-xs">
            <div className="flex justify-between py-2">
              <dt className="text-slate-600">Opening Cash</dt>
              <dd className="font-semibold">{formatINR(b.opening_cash_inr)}</dd>
            </div>
            <div className="flex justify-between py-2">
              <dt className="text-slate-600">+ Collected Sales</dt>
              <dd className="font-semibold text-emerald-700">{formatINR(b.collected_sales_inr)}</dd>
            </div>
            <div className="flex justify-between py-2">
              <dt className="text-slate-600">+ Loan Disbursements</dt>
              <dd className="font-semibold">{formatINR(b.loan_disbursements_inr)}</dd>
            </div>
            <div className="flex justify-between py-2">
              <dt className="text-slate-600">− Supplier Stock Payments</dt>
              <dd className="font-semibold text-rose-700">{formatINR(b.supplier_payments_inr)}</dd>
            </div>
            <div className="flex justify-between py-2">
              <dt className="text-slate-600">− Operating Expenses</dt>
              <dd className="font-semibold text-rose-700">{formatINR(b.operating_expenses_inr)}</dd>
            </div>
            <div className="flex justify-between py-2">
              <dt className="text-slate-600">− Debt Principal, Interest &amp; Fees</dt>
              <dd className="font-semibold text-rose-700">
                {formatINR(b.principal_repayments_inr + b.interest_paid_inr + b.paid_fees_inr)}
              </dd>
            </div>
            <div className="flex justify-between py-2.5 text-sm font-bold text-slate-900">
              <dt>= Closing Cash</dt>
              <dd>{formatINR(b.closing_cash_inr)}</dd>
            </div>
          </dl>
        </section>

        {/* Editable Assumptions + Channel Coverage */}
        <section className="space-y-4">
          <form
            onSubmit={handleUpdateAssumptions}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
          >
            <h2 className="text-sm font-bold text-slate-900">Editable Twin Assumptions</h2>
            {saveMsg && (
              <div className="rounded-lg bg-sky-50 border border-sky-200 p-2 text-xs text-sky-900">
                {saveMsg}
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Operating Reserve Target (INR)
                </label>
                <input
                  type="number"
                  min={0}
                  value={reserveInput}
                  onChange={(e) => setReserveInput(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Monthly Fixed Cost (INR)
                </label>
                <input
                  type="number"
                  min={0}
                  value={fixedInput}
                  onChange={(e) => setFixedInput(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
            </div>
            <button
              type="submit"
              className="rounded-lg bg-sky-700 px-4 py-2 text-xs font-semibold text-white hover:bg-sky-800"
            >
              Save Twin Parameters
            </button>
          </form>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900 mb-2">
              Data Coverage by Payment Channel (30d)
            </h2>
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-left text-slate-500">
                    <th className="py-1.5">Channel</th>
                    <th className="py-1.5">Records</th>
                    <th className="py-1.5">Units</th>
                    <th className="py-1.5 text-right">Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {twin.channel_coverage.map((c) => (
                    <tr key={c.channel}>
                      <td className="py-1.5 font-semibold uppercase">{c.channel}</td>
                      <td className="py-1.5">{c.records}</td>
                      <td className="py-1.5">{c.units}</td>
                      <td className="py-1.5 text-right">{formatINR(c.revenue_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-[11px] text-amber-800">
              Partial payment data (such as QR/UPI alone) are not complete business accounts; cash sales,
              stock counts, and supplier invoices are required for full profit accuracy.
            </p>
          </div>
        </section>
      </div>

      {/* Historical Sales vs Expenses Chart */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
        <h2 className="text-sm font-bold text-slate-900 mb-3">
          Historical Daily Revenue vs Operating Expenses (30d)
        </h2>
        <div className="h-64 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={twin.daily_series.map((d) => ({ ...d, shortDate: d.date.slice(5) }))}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis dataKey="shortDate" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Bar dataKey="revenue_inr" name="Revenue (INR)" fill="#0284c7" />
              <Bar dataKey="expenses_inr" name="Expenses (INR)" fill="#64748b" />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <ul className="mt-3 list-disc pl-5 text-xs text-slate-600 space-y-1">
          {twin.accounting_notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      </section>
    </div>
  );
}
