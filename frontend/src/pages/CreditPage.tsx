import React, { useEffect, useState } from 'react';
import { Calculator, FileText, Send, ShieldCheck } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR, formatPct } from '../utils/format';

interface CompareOption {
  option_key: string;
  label: string;
  result: {
    expected_profit_inr: number;
    expected_incremental_profit_inr: number;
    p50_end_cash_inr: number;
    prob_reserve_breach: number;
    prob_negative_cash: number;
    feasible: boolean;
    loan_summary: {
      loan_amount_inr: number;
      monthly_emi_inr: number;
      total_interest_inr: number;
      origination_fee_inr: number;
      total_repayment_inr: number;
      effective_annual_apr_pct: number;
      schedule: {
        installment_no: number;
        due_date: string;
        emi_inr: number;
        principal_inr: number;
        interest_inr: number;
        closing_balance_inr: number;
      }[];
    };
  };
}

interface MockOffer {
  lender_id: string;
  lender_name: string;
  not_a_lender_offer_disclaimer: string;
  principal_inr: number;
  tenure_months: number;
  nominal_annual_rate_pct: number;
  origination_fee_inr: number;
  net_disbursed_inr: number;
  monthly_emi_inr: number;
  total_interest_inr: number;
  total_repayment_inr: number;
  illustrative_annual_apr_pct: number;
  cooling_off_days: number;
  ranking_note: string;
}

export function CreditPage() {
  const { activeMerchantId, aiEnabled, user, refreshMerchants, consentVersion } = useApp();

  const [purpose, setPurpose] = useState<'stock' | 'equipment' | 'expansion' | 'maintenance'>('stock');
  const [amountInr, setAmountInr] = useState(50000);
  const [stockSpendInr, setStockSpendInr] = useState(40000);
  const [tenureMonths, setTenureMonths] = useState(6);
  const [upliftPct, setUpliftPct] = useState(10);

  const [compareData, setCompareData] = useState<{
    abstained?: boolean;
    message?: string;
    recommendation_status?: string;
    recommendation_reason?: string;
    ranking_formula_disclosure?: string;
    options?: CompareOption[];
  } | null>(null);
  const [offers, setOffers] = useState<MockOffer[]>([]);
  const [selectedScheduleKey, setSelectedScheduleKey] = useState<string>('requested_loan');
  const [kfsOffer, setKfsOffer] = useState<MockOffer | null>(null);

  // Partner Handoff Flow
  const [handoffPreview, setHandoffPreview] = useState<{
    recipient_lender: string;
    purpose: string;
    partner_share_consent_ready: boolean;
    minimal_fields_payload: Record<string, unknown>;
    notice: string;
  } | null>(null);
  const [handoffLenderId, setHandoffLenderId] = useState<string>('cauvery_fin_sim');
  const [confirmCheck, setConfirmCheck] = useState(false);
  const [handoffReceipt, setHandoffReceipt] = useState<{
    handoff_id: string;
    lender_name: string;
    status: string;
    external_network_calls: number;
    disclaimer: string;
  } | null>(null);

  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setError(null);
  }, [consentVersion]);

  const handleCompare = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setLoading(true);
    setError(null);
    setHandoffReceipt(null);
    try {
      const [comp, off] = await Promise.all([
        apiFetch<NonNullable<typeof compareData>>(`/api/merchants/${activeMerchantId}/compare`, {
          method: 'POST',
          body: JSON.stringify({
            horizon_days: 60,
            purpose,
            stock_purchase_inr: Number(stockSpendInr),
            loan_amount_inr: Number(amountInr),
            tenure_months: Number(tenureMonths),
            demand_uplift_pct: Number(upliftPct),
            ai_enabled: aiEnabled,
          }),
        }),
        apiFetch<{ offers: MockOffer[] }>(
          `/api/merchants/${activeMerchantId}/mock-offers?amount_inr=${Number(amountInr)}&tenure_months=${Number(tenureMonths)}`
        ),
      ]);
      setCompareData(comp);
      setOffers(off.offers);
      if (off.offers.length > 0) setHandoffLenderId(off.offers[0].lender_id);
    } catch (err) {
      setError(err);
    } finally {
      setLoading(false);
    }
  };

  const handlePreviewHandoff = async (lenderId: string) => {
    setError(null);
    setHandoffReceipt(null);
    setHandoffLenderId(lenderId);
    try {
      const prev = await apiFetch<NonNullable<typeof handoffPreview>>(
        `/api/merchants/${activeMerchantId}/partner-handoff/preview`,
        {
          method: 'POST',
          body: JSON.stringify({
            lender_id: lenderId,
            purpose: `${purpose} working capital`,
            requested_amount_inr: Number(amountInr),
            tenure_months: Number(tenureMonths),
          }),
        }
      );
      setHandoffPreview(prev);
    } catch (err) {
      setError(err);
    }
  };

  const handleGrantPartnerConsent = async (recipientName: string) => {
    setError(null);
    try {
      await apiFetch(`/api/merchants/${activeMerchantId}/consents/grant`, {
        method: 'POST',
        body: JSON.stringify({
          scope: 'partner_share',
          notice_version: '1.0',
          recipient: recipientName,
          expires_hours: 24,
        }),
      });
      await refreshMerchants();
      await handlePreviewHandoff(handoffLenderId);
    } catch (err) {
      setError(err);
    }
  };

  const handleConfirmHandoff = async () => {
    setError(null);
    try {
      const res = await apiFetch<{ receipt: NonNullable<typeof handoffReceipt> }>(
        `/api/merchants/${activeMerchantId}/partner-handoff/confirm`,
        {
          method: 'POST',
          body: JSON.stringify({
            lender_id: handoffLenderId,
            purpose: `${purpose} working capital`,
            requested_amount_inr: Number(amountInr),
            tenure_months: Number(tenureMonths),
            confirm_explicit_share: confirmCheck,
          }),
        }
      );
      setHandoffReceipt(res.receipt);
    } catch (err) {
      setError(err);
    }
  };

  const selectedOption = compareData?.options?.find((o) => o.option_key === selectedScheduleKey);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
          Smart Credit — Purpose-First Funding Optimizer
        </h1>
        <p className="mt-1 text-xs text-slate-500">
          Compares zero-loan, self-funded, smaller loan, requested loan, and grid-optimized plans.
          Illustrative terms only — no loan application, approval, or disbursement.
        </p>
      </div>

      {error ? <ConsentGateCard error={error} /> : null}

      <form
        onSubmit={handleCompare}
        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs grid gap-3 sm:grid-cols-5 items-end"
      >
        <div>
          <label className="block text-xs font-semibold text-slate-700">Purpose</label>
          <select
            value={purpose}
            onChange={(e) =>
              setPurpose(e.target.value as 'stock' | 'equipment' | 'expansion' | 'maintenance')
            }
            className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm"
          >
            <option value="stock">Stock Purchase</option>
            <option value="equipment">Equipment</option>
            <option value="expansion">Expansion</option>
            <option value="maintenance">Maintenance</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700">
            Requested Loan (INR)
          </label>
          <input
            type="number"
            min={0}
            value={amountInr}
            onChange={(e) => setAmountInr(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-sm tabular-nums"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700">Stock Spend (INR)</label>
          <input
            type="number"
            min={0}
            value={stockSpendInr}
            onChange={(e) => setStockSpendInr(Number(e.target.value))}
            className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-sm tabular-nums"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700">
            Tenure (Mo) / Uplift (%)
          </label>
          <div className="grid grid-cols-2 gap-1.5 mt-1">
            <input
              type="number"
              min={1}
              max={36}
              value={tenureMonths}
              onChange={(e) => setTenureMonths(Number(e.target.value))}
              aria-label="Tenure months"
              className="w-full rounded-lg border border-slate-200 px-2 py-1.5 text-sm tabular-nums"
            />
            <input
              type="number"
              min={-50}
              max={80}
              value={upliftPct}
              onChange={(e) => setUpliftPct(Number(e.target.value))}
              aria-label="Assumed demand uplift percent"
              className="w-full rounded-lg border border-slate-200 px-2 py-1.5 text-sm tabular-nums"
            />
          </div>
        </div>
        <button
          type="submit"
          disabled={loading}
          className="inline-flex items-center justify-center gap-2 rounded-full bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 transition-colors disabled:opacity-50"
        >
          <Calculator className="h-4 w-4" />
          {loading ? 'Comparing...' : 'Compare Plans'}
        </button>
      </form>

      {compareData?.abstained && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          {compareData.message}
        </div>
      )}

      {compareData && !compareData.abstained && compareData.options && (
        <>
          <div className="rounded-2xl border border-slate-200 border-l-4 border-l-emerald-500 bg-white p-5 shadow-2xs space-y-1.5">
            <div className="inline-flex items-center rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-700">
              Optimizer Verdict
            </div>
            <div className="font-bold text-base text-slate-900 capitalize">
              Optimizer Verdict: {compareData.recommendation_status?.replace(/_/g, ' ')}
            </div>
            <p className="text-xs text-slate-600">{compareData.recommendation_reason}</p>
            <p className="font-mono-code text-[11px] text-slate-400">
              {compareData.ranking_formula_disclosure}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs overflow-x-auto">
            <h2 className="text-sm font-bold text-slate-900 mb-3">
              5-Option Affordability &amp; Shortfall Comparison (60 Days)
            </h2>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50/70 text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  <th className="py-2.5 px-3">Option</th>
                  <th className="py-2.5 px-3 text-right">Loan</th>
                  <th className="py-2.5 px-3 text-right">EMI / mo</th>
                  <th className="py-2.5 px-3 text-right">Inc. Profit</th>
                  <th className="py-2.5 px-3 text-right">P50 End Cash</th>
                  <th className="py-2.5 px-3 text-right">Reserve Breach</th>
                  <th className="py-2.5 px-3 text-right">Feasible</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums">
                {compareData.options.map((opt) => {
                  const isZeroBest =
                    opt.option_key === 'self_funded' || opt.option_key === 'optimized_plan';
                  return (
                    <tr
                      key={opt.option_key}
                      onClick={() => setSelectedScheduleKey(opt.option_key)}
                      className={`cursor-pointer transition-colors ${
                        isZeroBest
                          ? 'bg-emerald-50/60 hover:bg-emerald-50'
                          : selectedScheduleKey === opt.option_key
                          ? 'bg-slate-50'
                          : 'hover:bg-slate-50'
                      }`}
                    >
                      <td className="py-2.5 px-3 font-semibold text-slate-900">
                        <div className="flex items-center gap-2">
                          <span>{opt.label}</span>
                          {opt.option_key === 'self_funded' && (
                            <span className="rounded-full bg-emerald-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                              Best Plan
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-700">
                        {formatINR(opt.result.loan_summary.loan_amount_inr)}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-700">
                        {formatINR(opt.result.loan_summary.monthly_emi_inr)}
                      </td>
                      <td className="py-2.5 px-3 text-right font-semibold text-slate-900">
                        {formatINR(opt.result.expected_incremental_profit_inr)}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-700">
                        {formatINR(opt.result.p50_end_cash_inr)}
                      </td>
                      <td className="py-2.5 px-3 text-right text-slate-700">
                        {formatPct(opt.result.prob_reserve_breach)}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                            opt.result.feasible
                              ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                              : 'border-rose-200 bg-rose-50 text-rose-700'
                          }`}
                        >
                          {opt.result.feasible ? 'Yes' : 'No'}
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {selectedOption && selectedOption.result.loan_summary.schedule.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs overflow-x-auto">
              <h2 className="text-sm font-bold text-slate-900 mb-3">
                Illustrative Repayment Schedule — {selectedOption.label} (APR{' '}
                {selectedOption.result.loan_summary.effective_annual_apr_pct}%)
              </h2>
              <table className="w-full text-xs">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/70 text-left text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    <th className="py-2 px-3">#</th>
                    <th className="py-2 px-3">Due Date</th>
                    <th className="py-2 px-3 text-right">EMI</th>
                    <th className="py-2 px-3 text-right">Principal</th>
                    <th className="py-2 px-3 text-right">Interest</th>
                    <th className="py-2 px-3 text-right">Closing Balance</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 tabular-nums">
                  {selectedOption.result.loan_summary.schedule.map((r) => (
                    <tr key={r.installment_no} className="hover:bg-slate-50">
                      <td className="py-2 px-3">{r.installment_no}</td>
                      <td className="py-2 px-3">{r.due_date}</td>
                      <td className="py-2 px-3 text-right font-semibold">{formatINR(r.emi_inr)}</td>
                      <td className="py-2 px-3 text-right">{formatINR(r.principal_inr)}</td>
                      <td className="py-2 px-3 text-right">{formatINR(r.interest_inr)}</td>
                      <td className="py-2 px-3 text-right">{formatINR(r.closing_balance_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {/* Simulated Mock Lenders + KFS + Separate Partner Handoff */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs space-y-4">
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Simulated Lending Terms &amp; Mock KFS (Zero Network Calls)
              </h2>
              <p className="text-xs text-slate-500">
                Fictional NBFC entities ranked strictly by lowest illustrative effective APR.
              </p>
            </div>
            <div className="grid gap-4 lg:grid-cols-2">
              <div className="space-y-3">
                {offers.map((of) => (
                  <div
                    key={of.lender_id}
                    className="rounded-xl border border-slate-200 bg-slate-50/40 p-4 text-xs flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="space-y-1">
                      <div className="font-bold text-slate-900">
                        {of.lender_name} ·{' '}
                        <span className="text-teal-700 tabular-nums">
                          {of.illustrative_annual_apr_pct}% APR
                        </span>
                      </div>
                      <div className="text-slate-600 tabular-nums">
                        Nominal {of.nominal_annual_rate_pct}% • EMI:{' '}
                        {formatINR(of.monthly_emi_inr)} • Fee: {formatINR(of.origination_fee_inr)}
                      </div>
                      <div className="text-slate-500 tabular-nums">
                        Net Disbursed: {formatINR(of.net_disbursed_inr)} • Total Repay:{' '}
                        {formatINR(of.total_repayment_inr)}
                      </div>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => setKfsOffer(of)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-[11px] font-semibold text-slate-800 hover:bg-slate-50"
                      >
                        <FileText className="h-3 w-3" /> Mock KFS
                      </button>
                      <button
                        type="button"
                        onClick={() => void handlePreviewHandoff(of.lender_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-slate-800"
                      >
                        <Send className="h-3 w-3" /> Simulate Partner Handoff
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <div>
                {kfsOffer ? (
                  <div className="rounded-xl border border-slate-200 bg-slate-50/50 p-5 text-xs space-y-3 h-full">
                    <div className="flex items-center justify-between">
                      <strong className="text-sm text-slate-900">
                        Mock Key Facts Statement (KFS) — {kfsOffer.lender_name}
                      </strong>
                      <button
                        type="button"
                        onClick={() => setKfsOffer(null)}
                        className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-50"
                      >
                        Close
                      </button>
                    </div>
                    <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 font-medium text-amber-800">
                      {kfsOffer.not_a_lender_offer_disclaimer}
                    </div>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 pt-1 tabular-nums">
                      <div>
                        <div className="text-[11px] text-slate-500">Principal</div>
                        <div className="font-bold text-slate-900">
                          {formatINR(kfsOffer.principal_inr)}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-500">Processing Fee</div>
                        <div className="font-bold text-slate-900">
                          {formatINR(kfsOffer.origination_fee_inr)}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-500">Net Disbursed</div>
                        <div className="font-bold text-slate-900">
                          {formatINR(kfsOffer.net_disbursed_inr)}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-500">Total Interest</div>
                        <div className="font-bold text-slate-900">
                          {formatINR(kfsOffer.total_interest_inr)}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-500">Total Repayment</div>
                        <div className="font-bold text-slate-900">
                          {formatINR(kfsOffer.total_repayment_inr)}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-500">Illustrative APR</div>
                        <div className="font-bold text-teal-700">
                          {kfsOffer.illustrative_annual_apr_pct}%
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-500">Cooling-off period</div>
                        <div className="font-bold text-slate-900">
                          {kfsOffer.cooling_off_days} days
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50/40 p-6 text-center text-xs text-slate-500 h-full flex items-center justify-center">
                    Click <strong>&nbsp;Mock KFS&nbsp;</strong> on any simulated NBFC card to inspect
                    an illustrative RBI-style Key Facts Statement.
                  </div>
                )}
              </div>
            </div>

            {handoffPreview && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs space-y-3">
                <div className="flex items-center gap-2 font-bold text-slate-900">
                  <ShieldCheck className="h-4 w-4 text-teal-600" />
                  <span>Simulate Partner Handoff Preview — {handoffPreview.recipient_lender}</span>
                </div>
                <p className="text-slate-700">{handoffPreview.notice}</p>
                <pre className="font-mono-code rounded-lg bg-white p-3 text-[11px] border border-slate-200 overflow-x-auto">
                  {JSON.stringify(handoffPreview.minimal_fields_payload, null, 2)}
                </pre>
                {!handoffPreview.partner_share_consent_ready ? (
                  <button
                    type="button"
                    onClick={() => void handleGrantPartnerConsent(handoffPreview.recipient_lender)}
                    className="rounded-full bg-amber-600 px-4 py-2 text-xs font-semibold text-white hover:bg-amber-700"
                  >
                    Grant Separate partner_share Consent for {handoffPreview.recipient_lender}
                  </button>
                ) : (
                  <div className="space-y-2">
                    <label className="flex items-center gap-2 text-xs font-medium text-slate-800">
                      <input
                        type="checkbox"
                        checked={confirmCheck}
                        onChange={(e) => setConfirmCheck(e.target.checked)}
                      />
                      <span>
                        I confirm generating a local simulated handoff receipt (no external network
                        transmission).
                      </span>
                    </label>
                    <button
                      type="button"
                      disabled={!confirmCheck}
                      onClick={() => void handleConfirmHandoff()}
                      className="rounded-full bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                    >
                      Confirm Simulated Handoff Receipt
                    </button>
                  </div>
                )}
              </div>
            )}

            {handoffReceipt && (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-xs text-emerald-950 space-y-1">
                <div className="font-bold">
                  Simulated Handoff Receipt Recorded: {handoffReceipt.handoff_id}
                </div>
                <div>
                  Lender: {handoffReceipt.lender_name} • Status: {handoffReceipt.status} • External
                  Network Calls: {handoffReceipt.external_network_calls}
                </div>
                <div>{handoffReceipt.disclaimer}</div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
