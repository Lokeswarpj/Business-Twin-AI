export function formatINR(value: number | null | undefined, maximumFractionDigits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits,
    minimumFractionDigits: 0,
  }).format(value);
}

export function formatNumberIN(value: number | null | undefined, digits = 1): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  return new Intl.NumberFormat('en-IN', {
    maximumFractionDigits: digits,
  }).format(value);
}

export function formatPct(fractionOrPct: number | null | undefined, isFraction = true): string {
  if (fractionOrPct === null || fractionOrPct === undefined || Number.isNaN(fractionOrPct)) {
    return '—';
  }
  const pct = isFraction ? fractionOrPct * 100 : fractionOrPct;
  return `${pct.toFixed(1)}%`;
}
