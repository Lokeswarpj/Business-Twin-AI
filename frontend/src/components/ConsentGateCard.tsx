import { useState } from 'react';
import { ShieldAlert } from 'lucide-react';
import { Link } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { ApiError } from '../api/client';
import { CONSENT_SCOPE_META, useOptionalApp } from '../context/AppContext';

interface ConsentGateCardProps {
  error: unknown;
}

export function ConsentGateCard({ error }: ConsentGateCardProps) {
  const { t } = useTranslation();
  const app = useOptionalApp();
  const [busyScope, setBusyScope] = useState<string | null>(null);
  const [toggleErr, setToggleErr] = useState<string | null>(null);

  const isApi = error instanceof ApiError;
  const detail = isApi && typeof error.detail === 'object' ? error.detail : null;

  if (detail && detail.code === 'CONSENT_REQUIRED') {
    const missing = detail.missing_scopes || [];
    const canInlineToggle = Boolean(app?.user && app?.activeMerchant);

    const handleInlineGrant = async (scope: string, granted: boolean) => {
      if (!app) return;
      setBusyScope(scope);
      setToggleErr(null);
      try {
        await app.toggleMerchantScope(scope, granted);
      } catch (err) {
        setToggleErr(err instanceof Error ? err.message : 'Unable to update consent.');
      } finally {
        setBusyScope(null);
      }
    };

    return (
      <div
        role="alert"
        className="rounded-2xl border border-amber-200 bg-white p-6 text-slate-900 shadow-xs"
      >
        <div className="flex items-start gap-3.5 border-l-4 border-amber-500 pl-4">
          <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
          <div className="flex-1 space-y-3">
            <h2 className="font-display text-2xl leading-tight text-slate-900">
              {t('common.consentRequired')}
            </h2>
            <p className="text-sm text-slate-600">
              This feature is blocked server-side until you grant explicit permission for:{' '}
              <span className="inline-flex flex-wrap gap-1.5 align-middle">
                {missing.map((scope: string) => (
                  <span
                    key={scope}
                    className="font-mono-code rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-900"
                  >
                    {scope}
                  </span>
                ))}
              </span>
              .
            </p>
            {detail.purpose && (
              <p className="text-xs text-slate-500">Purpose: {detail.purpose}</p>
            )}

            {/* Inline unbundled consent switches directly in UI */}
            {canInlineToggle && missing.length > 0 && app?.activeMerchant && (
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-2.5 max-w-xl">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  Grant Required Scope Directly ({app.activeMerchant.name})
                </div>
                {missing.map((scope: string) => {
                  const meta = CONSENT_SCOPE_META.find((m) => m.scope === scope);
                  const granted = app.activeMerchant?.active_scopes.includes(scope) ?? false;
                  const isBusy = busyScope === scope;
                  return (
                    <div
                      key={scope}
                      className="flex items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white px-3.5 py-2.5"
                    >
                      <div className="min-w-0">
                        <div className="text-xs font-semibold text-slate-900">
                          {meta?.label ?? scope}
                        </div>
                        <div className="text-[11px] text-slate-500">
                          {meta?.purpose ?? 'Unbundled optional DPDP processing scope'}
                        </div>
                      </div>
                      <button
                        type="button"
                        role="switch"
                        aria-checked={granted}
                        aria-label={`Grant ${scope} inline`}
                        disabled={isBusy}
                        onClick={() => void handleInlineGrant(scope, granted)}
                        className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition-colors disabled:opacity-50 ${
                          granted ? 'bg-emerald-600' : 'bg-slate-300 hover:bg-slate-400'
                        }`}
                      >
                        <span
                          className={`inline-block h-4 w-4 transform rounded-full bg-white shadow-xs transition-transform ${
                            granted ? 'translate-x-6' : 'translate-x-1'
                          }`}
                        />
                      </button>
                    </div>
                  );
                })}
                {toggleErr && <div className="text-xs text-rose-700">{toggleErr}</div>}
              </div>
            )}

            <div>
              <Link
                to="/privacy"
                className="inline-flex items-center rounded-full bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 transition-colors"
              >
                {t('common.goToPrivacy')}
              </Link>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div
      role="alert"
      className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
    >
      {error instanceof Error ? error.message : 'Unable to load requested data.'}
    </div>
  );
}
