import React, { useEffect, useState } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Play, Save } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR, formatPct } from '../utils/format';

interface SimulationResult {
  purpose: string;
  horizon_days: number;
  seed: number;
  n_paths: number;
  model_version: string;
  operating_reserve_inr: number;
  expected_revenue_inr: number;
  median_revenue_inr: number;
  expected_profit_inr: number;
  median_profit_inr: number;
  p10_profit_inr: number;
  p50_profit_inr: number;
  p90_profit_inr: number;
  p10_end_cash_inr: number;
  p50_end_cash_inr: number;
  p90_end_cash_inr: number;
  prob_reserve_breach: number;
  prob_negative_cash: number;
  expected_shortfall_inr: number;
  first_potential_breach_date: string | null;
  repayment_coverage_ratio: number | null;
  inventory_turnover: number;
  unsold_stock_value_inr: number;
  expected_incremental_profit_inr: number;
  remaining_debt_inr: number;
  feasible: boolean;
  feasibility_reasons: string[];
  limitations: string[];
  loan_summary: {
    loan_amount_inr: number;
    monthly_emi_inr: number;
    effective_annual_apr_pct: number;
    total_repayment_inr: number;
  };
  daily_fan: {
    date: string;
    p10_cash_inr: number;
    p50_cash_inr: number;
    p90_cash_inr: number;
    reserve_inr: number;
  }[];
}

export function WhatIfPage() {
  const { activeMerchantId, aiEnabled, user, consentVersion } = useApp();

  const [horizonDays, setHorizonDays] = useState<30 | 60 | 90>(60);
  const [purpose, setPurpose] = useState<'stock' | 'equipment' | 'expansion' | 'maintenance'>('stock');
  const [stockPurchaseInr, setStockPurchaseInr] = useState(40000);
  const [capexInr, setCapexInr] = useState(0);
  const [loanAmountInr, setLoanAmountInr] = useState(50000);
  const [tenureMonths, setTenureMonths] = useState(6);
  const [interestPct, setInterestPct] = useState(16.0);
  const [demandUpliftPct, setDemandUpliftPct] = useState(10);
  const [priceChangePct, setPriceChangePct] = useState(0);
  const [ownCashInr, setOwnCashInr] = useState(0);
  const [nPaths, setNPaths] = useState(500);

  const [scenarioName, setScenarioName] = useState('Festival Stock Plan ₹50k');
  const [simResult, setSimResult] = useState<{
    baseline: SimulationResult;
    proposal: SimulationResult;
  } | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    setError(null);
  }, [consentVersion]);

  const buildPayload = () => ({
    horizon_days: horizonDays,
    purpose,
    stock_purchase_inr: Number(stockPurchaseInr),
    capex_amount_inr: Number(capexInr),
    loan_amount_inr: Number(loanAmountInr),
    tenure_months: Number(tenureMonths),
    annual_interest_pct: Number(interestPct),
    demand_uplift_pct: Number(demandUpliftPct),
    price_change_pct: Number(priceChangePct),
    own_cash_contribution_inr: Number(ownCashInr),
    n_paths: Number(nPaths),
    ai_enabled: aiEnabled,
  });

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user) return;
    setRunning(true);
    setError(null);
    setSavedNotice(null);
    try {
      const res = await apiFetch<{ baseline: SimulationResult; proposal: SimulationResult }>(
        `/api/merchants/${activeMerchantId}/simulate`,
        {
          method: 'POST',
          body: JSON.stringify(buildPayload()),
        }
      );
      setSimResult(res);
    } catch (err) {
      setError(err);
    } finally {
      setRunning(false);
    }
  };

  const handleSave = async () => {
    setSavedNotice(null);
    setError(null);
    try {
      const res = await apiFetch<{ scenario: { id: string; name: string } }>(
        `/api/merchants/${activeMerchantId}/scenarios`,
        {
          method: 'POST',
          body: JSON.stringify({ name: scenarioName, inputs: buildPayload() }),
        }
      );
      setSavedNotice(`Saved scenario "${res.scenario.name}" (available in Reports).`);
    } catch (err) {
      setError(err);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
          What-if Monte Carlo Lab
        </h1>
        <p className="mt-1 text-xs text-slate-500">
          Paired common-path simulation comparing your proposal against a no-action baseline.
        </p>
      </div>

      {error ? <ConsentGateCard error={error} /> : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleRun}
          className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
        >
          <div className="flex flex-wrap gap-1.5">
            <button
              type="button"
              onClick={() => {
                setPurpose('stock');
                setStockPurchaseInr(40000);
                setLoanAmountInr(50000);
                setCapexInr(0);
                setDemandUpliftPct(12);
              }}
              className="rounded-md border border-slate-200 px-2 py-1 text-[11px] hover:bg-slate-50"
            >
              Preset: ₹50k Stock Loan
            </button>
            <button
              type="button"
              onClick={() => {
                setPurpose('stock');
                setStockPurchaseInr(25000);
                setLoanAmountInr(0);
                setCapexInr(0);
                setDemandUpliftPct(8);
              }}
              className="rounded-md border border-slate-200 px-2 py-1 text-[11px] hover:bg-slate-50"
            >
              Preset: Self-Funded Stock
            </button>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
            <div>
              <label className="block text-xs font-semibold text-slate-700">Purpose</label>
              <select
                value={purpose}
                onChange={(e) =>
                  setPurpose(e.target.value as 'stock' | 'equipment' | 'expansion' | 'maintenance')
                }
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value="stock">Inventory / Stock</option>
                <option value="equipment">Equipment (Capex)</option>
                <option value="expansion">Store Expansion</option>
                <option value="maintenance">Maintenance</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">Horizon (Days)</label>
              <select
                value={horizonDays}
                onChange={(e) => setHorizonDays(Number(e.target.value) as 30 | 60 | 90)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              >
                <option value={30}>30 Days</option>
                <option value={60}>60 Days</option>
                <option value={90}>90 Days</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                New Stock Purchase (INR)
              </label>
              <input
                type="number"
                min={0}
                value={stockPurchaseInr}
                onChange={(e) => setStockPurchaseInr(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Proposed Loan Amount (INR)
              </label>
              <input
                type="number"
                min={0}
                value={loanAmountInr}
                onChange={(e) => setLoanAmountInr(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700">
                Equipment Capex (INR)
              </label>
              <input
                type="number"
                min={0}
                value={capexInr}
                onChange={(e) => setCapexInr(Number(e.target.value))}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
              />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Tenure (Mo)</label>
                <input
                  type="number"
                  min={1}
                  max={36}
                  value={tenureMonths}
                  onChange={(e) => setTenureMonths(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Rate (% p.a.)</label>
                <input
                  type="number"
                  min={0}
                  max={45}
                  step={0.5}
                  value={interestPct}
                  onChange={(e) => setInterestPct(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Assumed Demand Uplift (%)
                </label>
                <input
                  type="number"
                  min={-50}
                  max={80}
                  value={demandUpliftPct}
                  onChange={(e) => setDemandUpliftPct(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Price Change (%)
                </label>
                <input
                  type="number"
                  min={-30}
                  max={30}
                  value={priceChangePct}
                  onChange={(e) => setPriceChangePct(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="block text-xs font-semibold text-slate-700">Own Cash (INR)</label>
                <input
                  type="number"
                  min={0}
                  value={ownCashInr}
                  onChange={(e) => setOwnCashInr(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">MC Paths</label>
                <input
                  type="number"
                  min={50}
                  max={1000}
                  value={nPaths}
                  onChange={(e) => setNPaths(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-2.5 py-1.5 text-sm"
                />
              </div>
            </div>
          </div>

          <button
            type="submit"
            disabled={running}
            className="w-full inline-flex items-center justify-center gap-2 rounded-full bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 transition-colors disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            {running ? 'Simulating Paths...' : 'Run Simulation'}
          </button>
        </form>

        {/* Results Column */}
        <div className="lg:col-span-2 space-y-4">
          {!simResult ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center text-sm text-slate-500">
              Configure assumptions and click <strong>Run Simulation</strong> to simulate daily cash,
              reserve breach risk, and net profit vs no-action baseline.
            </div>
          ) : (
            <>
              <div className="grid gap-3 sm:grid-cols-4">
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] text-slate-500">P50 Net Profit</div>
                  <div className="text-lg font-bold text-slate-900">
                    {formatINR(simResult.proposal.p50_profit_inr)}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Incremental: {formatINR(simResult.proposal.expected_incremental_profit_inr)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] text-slate-500">P50 End Cash</div>
                  <div className="text-lg font-bold text-slate-900">
                    {formatINR(simResult.proposal.p50_end_cash_inr)}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    P10: {formatINR(simResult.proposal.p10_end_cash_inr)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] text-slate-500">Reserve Breach Risk</div>
                  <div
                    className={`text-lg font-bold ${
                      simResult.proposal.prob_reserve_breach <= 0.2
                        ? 'text-emerald-700'
                        : 'text-rose-700'
                    }`}
                  >
                    {formatPct(simResult.proposal.prob_reserve_breach)}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Negative cash: {formatPct(simResult.proposal.prob_negative_cash)}
                  </div>
                </div>
                <div className="rounded-xl border border-slate-200 bg-white p-3.5">
                  <div className="text-[11px] text-slate-500">Monthly EMI &amp; Debt</div>
                  <div className="text-lg font-bold text-slate-900">
                    {formatINR(simResult.proposal.loan_summary.monthly_emi_inr)}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    End Debt: {formatINR(simResult.proposal.remaining_debt_inr)}
                  </div>
                </div>
              </div>

              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
                <h2 className="text-sm font-bold text-slate-900 mb-3">
                  Projected Cash Trajectory (P10 / P50 / P90) vs Operating Reserve
                </h2>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={simResult.proposal.daily_fan.map((d) => ({
                        ...d,
                        shortDate: d.date.slice(5),
                      }))}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="shortDate" tick={{ fontSize: 11 }} />
                      <YAxis tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <ReferenceLine
                        y={simResult.proposal.operating_reserve_inr}
                        stroke="#E11D48"
                        strokeDasharray="4 4"
                        label="Reserve"
                      />
                      <Area
                        isAnimationActive={false}
                        type="monotone"
                        dataKey="p90_cash_inr"
                        name="P90 Cash (INR)"
                        stroke="#99F6E4"
                        fill="#CCFBF1"
                      />
                      <Area
                        isAnimationActive={false}
                        type="monotone"
                        dataKey="p50_cash_inr"
                        name="Median P50 Cash (INR)"
                        stroke="#0D9488"
                        fill="none"
                        strokeWidth={2}
                      />
                      <Area
                        isAnimationActive={false}
                        type="monotone"
                        dataKey="p10_cash_inr"
                        name="Downside P10 Cash (INR)"
                        stroke="#0F172A"
                        fill="none"
                        strokeDasharray="3 3"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>

              {/* Baseline vs Proposal Comparison & Save */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
                <h2 className="text-sm font-bold text-slate-900">Baseline vs Proposal Summary</h2>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-left text-slate-500">
                        <th className="py-1.5">Metric</th>
                        <th className="py-1.5 text-right">No Action Baseline</th>
                        <th className="py-1.5 text-right">Proposed Scenario</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      <tr>
                        <td className="py-1.5">Expected Revenue</td>
                        <td className="py-1.5 text-right">{formatINR(simResult.baseline.expected_revenue_inr)}</td>
                        <td className="py-1.5 text-right font-semibold">{formatINR(simResult.proposal.expected_revenue_inr)}</td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Expected Net Profit</td>
                        <td className="py-1.5 text-right">{formatINR(simResult.baseline.expected_profit_inr)}</td>
                        <td className="py-1.5 text-right font-semibold">{formatINR(simResult.proposal.expected_profit_inr)}</td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Reserve Breach Prob</td>
                        <td className="py-1.5 text-right">{formatPct(simResult.baseline.prob_reserve_breach)}</td>
                        <td className="py-1.5 text-right font-semibold">{formatPct(simResult.proposal.prob_reserve_breach)}</td>
                      </tr>
                      <tr>
                        <td className="py-1.5">Repayment Coverage Ratio</td>
                        <td className="py-1.5 text-right">{simResult.baseline.repayment_coverage_ratio ?? 'No debt'}</td>
                        <td className="py-1.5 text-right font-semibold">{simResult.proposal.repayment_coverage_ratio ?? 'No debt'}</td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-2">
                  <input
                    type="text"
                    value={scenarioName}
                    onChange={(e) => setScenarioName(e.target.value)}
                    aria-label="Scenario name"
                    className="flex-1 min-w-48 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => void handleSave()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    <Save className="h-3.5 w-3.5" /> Save Scenario
                  </button>
                </div>
                {savedNotice && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-900">
                    {savedNotice}
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
