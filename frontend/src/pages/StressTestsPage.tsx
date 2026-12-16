import { useEffect, useState } from 'react';
import { AlertTriangle } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR, formatPct } from '../utils/format';

const PRESETS = [
  { id: 'demand_drop_30', label: '30% Demand Drop' },
  { id: 'supplier_cost_15', label: '15% Supplier Cost Surge' },
  { id: 'closure_7d', label: '7-Day Shop Closure' },
  { id: 'emergency_20k', label: 'INR 20,000 Emergency Expense' },
  { id: 'festival_surge_35', label: '35% Festival Surge' },
  { id: 'combined_adverse', label: 'Combined Adverse Stress' },
] as const;

interface StressMetricBlock {
  expected_profit_inr: number;
  p50_end_cash_inr: number;
  p10_end_cash_inr: number;
  prob_reserve_breach: number;
  prob_negative_cash: number;
  expected_shortfall_inr: number;
}

export function StressTestsPage() {
  const { activeMerchantId, aiEnabled, user, consentVersion } = useApp();
  const [preset, setPreset] = useState<(typeof PRESETS)[number]['id']>('demand_drop_30');
  const [loanInr, setLoanInr] = useState(50000);
  const [res, setRes] = useState<{
    preset_label: string;
    baseline: StressMetricBlock;
    stressed: StressMetricBlock;
    zero_new_loan_under_stress: StressMetricBlock;
  } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [running, setRunning] = useState(false);

  useEffect(() => {
    setError(null);
  }, [consentVersion]);

  const runStress = async () => {
    if (!user) return;
    setRunning(true);
    setError(null);
    try {
      const data = await apiFetch<NonNullable<typeof res>>(
        `/api/merchants/${activeMerchantId}/stress-test`,
        {
          method: 'POST',
          body: JSON.stringify({
            preset,
            base_inputs: {
              horizon_days: 60,
              purpose: 'stock',
              stock_purchase_inr: 40000,
              loan_amount_inr: Number(loanInr),
              ai_enabled: aiEnabled,
            },
          }),
        }
      );
      setRes(data);
    } catch (err) {
      setError(err);
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
          Adverse Stress Testing
        </h1>
        <p className="mt-1 text-xs text-slate-500">
          Test resilience under demand drops, supplier inflation, temporary closures, and emergency
          shocks on common Monte Carlo paths.
        </p>
      </div>

      {error ? <ConsentGateCard error={error} /> : null}

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
        <div className="flex flex-wrap gap-2">
          {PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              onClick={() => setPreset(p.id)}
              className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                preset === p.id
                  ? 'border-slate-900 bg-slate-900 text-white'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-end gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700">
              Proposed Loan Under Test (INR)
            </label>
            <input
              type="number"
              min={0}
              value={loanInr}
              onChange={(e) => setLoanInr(Number(e.target.value))}
              className="mt-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
            />
          </div>
          <button
            type="button"
            onClick={() => void runStress()}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            <AlertTriangle className="h-4 w-4" />
            {running ? 'Running Stress Test...' : 'Run Stress Test'}
          </button>
        </div>
      </div>

      {res && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
          <h2 className="text-sm font-bold text-slate-900 mb-3">
            Resilience Comparison — {res.preset_label}
          </h2>
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-left text-slate-500">
                <th className="py-2">Metric (60 Days)</th>
                <th className="py-2 text-right">Unstressed Proposal</th>
                <th className="py-2 text-right">Stressed Proposal</th>
                <th className="py-2 text-right">Zero-Loan Under Stress</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              <tr>
                <td className="py-2">Expected Net Profit</td>
                <td className="py-2 text-right">{formatINR(res.baseline.expected_profit_inr)}</td>
                <td className="py-2 text-right font-semibold">{formatINR(res.stressed.expected_profit_inr)}</td>
                <td className="py-2 text-right">{formatINR(res.zero_new_loan_under_stress.expected_profit_inr)}</td>
              </tr>
              <tr>
                <td className="py-2">P50 End Cash</td>
                <td className="py-2 text-right">{formatINR(res.baseline.p50_end_cash_inr)}</td>
                <td className="py-2 text-right font-semibold">{formatINR(res.stressed.p50_end_cash_inr)}</td>
                <td className="py-2 text-right">{formatINR(res.zero_new_loan_under_stress.p50_end_cash_inr)}</td>
              </tr>
              <tr>
                <td className="py-2">Reserve Breach Probability</td>
                <td className="py-2 text-right">{formatPct(res.baseline.prob_reserve_breach)}</td>
                <td className="py-2 text-right font-bold text-rose-700">{formatPct(res.stressed.prob_reserve_breach)}</td>
                <td className="py-2 text-right font-semibold">{formatPct(res.zero_new_loan_under_stress.prob_reserve_breach)}</td>
              </tr>
              <tr>
                <td className="py-2">Negative Cash Probability</td>
                <td className="py-2 text-right">{formatPct(res.baseline.prob_negative_cash)}</td>
                <td className="py-2 text-right">{formatPct(res.stressed.prob_negative_cash)}</td>
                <td className="py-2 text-right">{formatPct(res.zero_new_loan_under_stress.prob_negative_cash)}</td>
              </tr>
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
