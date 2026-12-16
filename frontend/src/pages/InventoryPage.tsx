import React, { useCallback, useEffect, useState } from 'react';
import { PackagePlus } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';
import { formatINR } from '../utils/format';

interface InventoryItem {
  id: string;
  sku_code: string;
  name: string;
  category: string;
  unit_price_inr: number;
  unit_cost_inr: number;
  current_stock_units: number;
  reorder_point_units: number;
  safety_stock_units: number;
  lead_time_days: number;
  avg_daily_units_30d: number;
  recent_stockout_units_30d: number;
  days_of_cover: number | null;
  cash_tied_up_inr: number;
  needs_reorder: boolean;
  suggested_reorder_units: number;
  estimated_reorder_cost_inr: number;
}

export function InventoryPage() {
  const { activeMerchantId, user, consentVersion } = useApp();
  const [data, setData] = useState<{
    has_sku_data: boolean;
    total_cash_tied_up_inr: number;
    items: InventoryItem[];
    note: string;
  } | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);

  const [skuCode, setSkuCode] = useState('');
  const [eventType, setEventType] = useState<'restock' | 'writeoff' | 'adjustment'>('restock');
  const [qtyDelta, setQtyDelta] = useState(10);
  const [note, setNote] = useState('Manual restock');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadInventory = useCallback(() => {
    if (!user || !activeMerchantId) return;
    setLoading(true);
    setError(null);
    apiFetch<NonNullable<typeof data>>(`/api/merchants/${activeMerchantId}/inventory`)
      .then((res) => {
        setData(res);
        if (res.items.length > 0 && !skuCode) setSkuCode(res.items[0].sku_code);
      })
      .catch((err) => {
        setError(err);
        setData(null);
      })
      .finally(() => setLoading(false));
  }, [activeMerchantId, skuCode, user, consentVersion]);

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  const handleEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    try {
      const res = await apiFetch<{ sku_code: string; new_stock_units: number }>(
        `/api/merchants/${activeMerchantId}/inventory/events`,
        {
          method: 'POST',
          body: JSON.stringify({
            sku_code: skuCode,
            event_type: eventType,
            quantity_delta: Number(qtyDelta),
            event_date: '2026-12-16',
            note,
          }),
        }
      );
      setStatusMsg(`Updated ${res.sku_code} stock to ${res.new_stock_units} units.`);
      loadInventory();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : 'Inventory update failed.');
    }
  };

  if (loading) return <div className="p-6 text-sm text-slate-600">Loading inventory...</div>;
  if (error) return <ConsentGateCard error={error} />;
  if (!data) return null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
          Inventory &amp; SKU Reorder Planner
        </h1>
        <p className="mt-1 text-xs text-slate-500 tabular-nums">
          Total cash tied up in inventory: <strong>{formatINR(data.total_cash_tied_up_inr)}</strong>{' '}
          • {data.note}
        </p>
      </div>

      {!data.has_sku_data ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
          {data.note}
        </div>
      ) : (
        <>
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-left text-slate-500">
                  <th className="py-2">SKU</th>
                  <th className="py-2">Item</th>
                  <th className="py-2 text-right">Stock</th>
                  <th className="py-2 text-right">30d Avg/Day</th>
                  <th className="py-2 text-right">Cover (Days)</th>
                  <th className="py-2 text-right">Cash Tied Up</th>
                  <th className="py-2 text-right">Reorder Suggestion</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.items.map((item) => (
                  <tr key={item.id}>
                    <td className="py-2 font-mono font-semibold">{item.sku_code}</td>
                    <td className="py-2">
                      <div>{item.name}</div>
                      <div className="text-[11px] text-slate-500">
                        Lead {item.lead_time_days}d • Safety {item.safety_stock_units}u • 30d
                        stockouts: {item.recent_stockout_units_30d}u
                      </div>
                    </td>
                    <td className="py-2 text-right font-semibold">{item.current_stock_units}</td>
                    <td className="py-2 text-right">{item.avg_daily_units_30d}</td>
                    <td className="py-2 text-right">{item.days_of_cover ?? '—'}</td>
                    <td className="py-2 text-right">{formatINR(item.cash_tied_up_inr)}</td>
                    <td className="py-2 text-right">
                      {item.needs_reorder ? (
                        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                          Order {item.suggested_reorder_units}u (
                          {formatINR(item.estimated_reorder_cost_inr)})
                        </span>
                      ) : (
                        <span className="text-emerald-700 font-medium">Adequate</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <form
            onSubmit={handleEvent}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
          >
            <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
              <PackagePlus className="h-4 w-4 text-sky-700" />
              <span>Record Stock Movement (Restock / Writeoff / Adjustment)</span>
            </div>
            {statusMsg && (
              <div className="rounded-lg border border-sky-200 bg-sky-50 p-2.5 text-xs text-sky-900">
                {statusMsg}
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-4 items-end">
              <div>
                <label className="block text-xs font-semibold text-slate-700">SKU</label>
                <select
                  value={skuCode}
                  onChange={(e) => setSkuCode(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                >
                  {data.items.map((it) => (
                    <option key={it.sku_code} value={it.sku_code}>
                      {it.sku_code} — {it.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Event Type</label>
                <select
                  value={eventType}
                  onChange={(e) =>
                    setEventType(e.target.value as 'restock' | 'writeoff' | 'adjustment')
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                >
                  <option value="restock">Restock (+)</option>
                  <option value="writeoff">Writeoff (-)</option>
                  <option value="adjustment">Adjustment</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700">Quantity</label>
                <input
                  type="number"
                  value={qtyDelta}
                  onChange={(e) => setQtyDelta(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
              </div>
              <button
                type="submit"
                className="rounded-lg bg-sky-700 px-4 py-2 text-sm font-semibold text-white hover:bg-sky-800"
              >
                Apply Stock Event
              </button>
            </div>
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Note"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
            />
          </form>
        </>
      )}
    </div>
  );
}
