import React, { useCallback, useEffect, useState } from 'react';
import { Download, FileUp, RotateCcw, Shield, Trash2 } from 'lucide-react';
import { apiFetch, apiUrl } from '../api/client';
import { useApp } from '../context/AppContext';

interface ConsentItem {
  scope: string;
  purpose: string;
  granted: boolean;
  notice_version: string;
  recipient: string | null;
  consent_version: number;
  updated_at: string | null;
}

interface NoticeItem {
  id: string;
  version: string;
  language: string;
  title: string;
  body_markdown: string;
  retention_summary: string;
  grievance_contact: string;
}

interface AuditItem {
  id: string;
  event_type: string;
  outcome: string;
  resource: string;
  detail_safe: Record<string, unknown>;
  created_at: string;
}

interface RightsTicket {
  id: string;
  request_type: string;
  subject: string;
  description: string;
  status: string;
  resolution_note: string | null;
  created_at: string;
}

export function PrivacySettingsPage() {
  const { activeMerchantId, activeMerchant, language, refreshMerchants, user, consentVersion } =
    useApp();

  const [notices, setNotices] = useState<NoticeItem[]>([]);
  const [consents, setConsents] = useState<ConsentItem[]>([]);
  const [audits, setAudits] = useState<AuditItem[]>([]);
  const [tickets, setTickets] = useState<RightsTicket[]>([]);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);

  // Manual Entry
  const [entryType, setEntryType] = useState<'sale' | 'expense'>('sale');
  const [entryDate, setEntryDate] = useState('2026-12-16');
  const [entryAmount, setEntryAmount] = useState(1500);
  const [entryUnits, setEntryUnits] = useState(5);
  const [entryChannel, setEntryChannel] = useState<'upi' | 'cash' | 'card'>('upi');
  const [entryNote, setEntryNote] = useState('Manual counter entry');

  // CSV Import Wizard
  const [importKind, setImportKind] = useState<'sales' | 'expenses' | 'inventory'>('expenses');
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [previewResult, setPreviewResult] = useState<{
    valid: boolean;
    valid_row_count: number;
    preview_token: string | null;
    errors: { row: number; error: string }[];
    notice?: string;
  } | null>(null);

  // Grievance / Rights Ticket
  const [reqType, setReqType] = useState<'access' | 'correction' | 'erasure' | 'grievance'>('grievance');
  const [reqSubject, setReqSubject] = useState('');
  const [reqDesc, setReqDesc] = useState('');

  // Export & Delete
  const [exportedJson, setExportedJson] = useState<string | null>(null);
  const [deletePhrase, setDeletePhrase] = useState('');
  const [resetPhrase, setResetPhrase] = useState('');

  const loadPrivacyData = useCallback(() => {
    apiFetch<{ notices: NoticeItem[] }>(`/api/privacy/notices?language=${language}`)
      .then((res) => setNotices(res.notices))
      .catch(() => setNotices([]));

    if (!user || !activeMerchantId) return;
    Promise.all([
      apiFetch<{ effective_consents: ConsentItem[] }>(`/api/merchants/${activeMerchantId}/consents`),
      apiFetch<{ events: AuditItem[] }>(`/api/merchants/${activeMerchantId}/audit?limit=25`),
      apiFetch<{ tickets: RightsTicket[] }>(`/api/merchants/${activeMerchantId}/rights-requests`),
    ])
      .then(([c, a, t]) => {
        setConsents(c.effective_consents);
        setAudits(a.events);
        setTickets(t.tickets);
      })
      .catch((err) => setErrMsg(err instanceof Error ? err.message : 'Failed to load privacy state.'));
  }, [activeMerchantId, language, user, consentVersion]);

  useEffect(() => {
    loadPrivacyData();
  }, [loadPrivacyData]);

  const toggleConsent = async (item: ConsentItem) => {
    setStatusMsg(null);
    setErrMsg(null);
    try {
      if (item.granted) {
        const res = await apiFetch<{ invalidated_derived_records: number }>(
          `/api/merchants/${activeMerchantId}/consents/revoke`,
          {
            method: 'POST',
            body: JSON.stringify({ scope: item.scope, notice_version: '1.0' }),
          }
        );
        setStatusMsg(
          `Revoked ${item.scope}. Invalidated ${res.invalidated_derived_records} cached derived record(s).`
        );
      } else {
        await apiFetch(`/api/merchants/${activeMerchantId}/consents/grant`, {
          method: 'POST',
          body: JSON.stringify({
            scope: item.scope,
            notice_version: '1.0',
            recipient:
              item.scope === 'partner_share' ? 'Sahyadri Microfin NBFC (Simulated)' : undefined,
          }),
        });
        setStatusMsg(`Granted ${item.scope} consent (v1.0).`);
      }
      await refreshMerchants();
      loadPrivacyData();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Consent update failed.');
    }
  };

  const handleManualEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    setErrMsg(null);
    try {
      await apiFetch(`/api/merchants/${activeMerchantId}/transactions`, {
        method: 'POST',
        body: JSON.stringify({
          entry_type: entryType,
          entry_date: entryDate,
          amount_inr: Number(entryAmount),
          units: Number(entryUnits),
          channel: entryChannel,
          category: 'supplies',
          note: entryNote,
        }),
      });
      setStatusMsg(`Recorded manual ${entryType} and recomputed digital twin.`);
      loadPrivacyData();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Manual entry failed.');
    }
  };

  const handleCsvPreview = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!csvFile) return;
    setStatusMsg(null);
    setErrMsg(null);
    const fd = new FormData();
    fd.append('import_kind', importKind);
    fd.append('file', csvFile);
    try {
      const res = await apiFetch<NonNullable<typeof previewResult>>(
        `/api/merchants/${activeMerchantId}/import/preview`,
        { method: 'POST', body: fd }
      );
      setPreviewResult(res);
    } catch (err) {
      setPreviewResult(null);
      setErrMsg(err instanceof Error ? err.message : 'CSV preview failed.');
    }
  };

  const handleCsvCommit = async () => {
    if (!previewResult?.preview_token) return;
    setStatusMsg(null);
    setErrMsg(null);
    try {
      const res = await apiFetch<{ rows_committed: number; recomputed_snapshots: number }>(
        `/api/merchants/${activeMerchantId}/import/commit`,
        {
          method: 'POST',
          body: JSON.stringify({
            import_kind: importKind,
            preview_token: previewResult.preview_token,
          }),
        }
      );
      setStatusMsg(
        `Committed ${res.rows_committed} CSV row(s) and recomputed ${res.recomputed_snapshots} daily snapshots.`
      );
      setPreviewResult(null);
      loadPrivacyData();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'CSV commit failed.');
    }
  };

  const handleExportOwnData = async () => {
    setErrMsg(null);
    try {
      const data = await apiFetch<Record<string, unknown>>(
        `/api/merchants/${activeMerchantId}/privacy/export`,
        { method: 'POST' }
      );
      setExportedJson(JSON.stringify(data, null, 2));
      loadPrivacyData();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Export failed.');
    }
  };

  const handleSubmitTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch(`/api/merchants/${activeMerchantId}/rights-requests`, {
        method: 'POST',
        body: JSON.stringify({
          request_type: reqType,
          subject: reqSubject,
          description: reqDesc,
        }),
      });
      setReqSubject('');
      setReqDesc('');
      setStatusMsg('Logged DPDP rights / grievance request locally.');
      loadPrivacyData();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Ticket submission failed.');
    }
  };

  const handleDeleteMerchantData = async () => {
    setErrMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch(`/api/merchants/${activeMerchantId}/data`, {
        method: 'DELETE',
        body: JSON.stringify({ confirmation_phrase: deletePhrase }),
      });
      setDeletePhrase('');
      setStatusMsg('Deleted merchant raw & derived records (minimal audit entry retained).');
      await refreshMerchants();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Delete failed.');
    }
  };

  const handleResetDemo = async () => {
    setErrMsg(null);
    setStatusMsg(null);
    try {
      await apiFetch('/api/demo/reset', {
        method: 'POST',
        body: JSON.stringify({ confirmation_phrase: resetPhrase }),
      });
      setResetPhrase('');
      setStatusMsg('Reset seeded demo dataset with all optional consents back to OFF.');
      await refreshMerchants();
      loadPrivacyData();
    } catch (err) {
      setErrMsg(err instanceof Error ? err.message : 'Reset failed.');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
          Privacy Centre, Consent &amp; Data Ingestion
        </h1>
        <p className="mt-1 text-xs text-slate-500">
          DPDP Act 2023 / Rules 2025 privacy-by-design controls • Synthetic demo data only.
        </p>
      </div>

      {statusMsg && (
        <div className="rounded-xl border border-emerald-300 bg-emerald-50 p-3 text-xs font-medium text-emerald-950">
          {statusMsg}
        </div>
      )}
      {errMsg && (
        <div className="rounded-xl border border-rose-300 bg-rose-50 p-3 text-xs font-medium text-rose-950">
          {errMsg}
        </div>
      )}

      {/* Versioned Multilingual Privacy Notice */}
      {notices.map((n) => (
        <section
          key={n.id}
          className="rounded-2xl border border-slate-200 border-l-4 border-l-teal-600 bg-white p-5 text-xs space-y-2 shadow-2xs"
        >
          <div className="flex items-center gap-2 font-bold text-sm text-slate-900">
            <Shield className="h-4 w-4 text-teal-600" />
            <span>{n.title}</span>
          </div>
          <p className="text-slate-700 leading-relaxed">{n.body_markdown}</p>
          <div className="text-slate-600">
            <strong>Retention:</strong> {n.retention_summary} • <strong>Grievance:</strong>{' '}
            {n.grievance_contact}
          </div>
        </section>
      ))}

      {/* Granular Unbundled Consent Matrix */}
      {user && (
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-sm font-bold text-slate-900">
            Unbundled Permissions — {activeMerchant?.name}
          </h2>
          <div className="divide-y divide-slate-100">
            {consents.map((c) => (
              <div
                key={c.scope}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-xs"
              >
                <div>
                  <div className="font-mono font-bold text-slate-900">{c.scope}</div>
                  <div className="text-slate-600">{c.purpose}</div>
                  {c.recipient && (
                    <div className="text-[11px] text-sky-700">Recipient: {c.recipient}</div>
                  )}
                </div>
                <button
                  type="button"
                  data-testid={`consent-toggle-${c.scope}`}
                  onClick={() => void toggleConsent(c)}
                  className={`inline-flex items-center gap-2.5 rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                    c.granted
                      ? 'border-emerald-600 bg-emerald-50 text-emerald-800 hover:border-rose-300 hover:bg-rose-50 hover:text-rose-800'
                      : 'border-slate-200 bg-white text-slate-700 hover:border-slate-400 hover:bg-slate-50'
                  }`}
                >
                  <span
                    aria-hidden="true"
                    className={`relative inline-flex h-4 w-7 items-center rounded-full transition-colors ${
                      c.granted ? 'bg-emerald-600' : 'bg-slate-300'
                    }`}
                  >
                    <span
                      className={`inline-block h-3 w-3 transform rounded-full bg-white transition-transform ${
                        c.granted ? 'translate-x-3.5' : 'translate-x-0.5'
                      }`}
                    />
                  </span>
                  <span>{c.granted ? 'Granted (Click to Revoke)' : 'OFF (Click to Grant)'}</span>
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* CSV Import + Manual Entry */}
      {user && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <FileUp className="h-4 w-4 text-sky-700" />
                <span>Synthetic CSV Import Wizard</span>
              </div>
              <div className="flex gap-2 text-[11px]">
                <a href={apiUrl('/api/templates/sales')} className="text-sky-700 underline">
                  sales.csv
                </a>
                <a href={apiUrl('/api/templates/expenses')} className="text-sky-700 underline">
                  expenses.csv
                </a>
                <a href={apiUrl('/api/templates/inventory')} className="text-sky-700 underline">
                  inventory.csv
                </a>
              </div>
            </div>
            <p className="text-[11px] text-amber-800">
              Synthetic templates only. Files with PAN, Aadhaar, UPI PIN, phone, or bank accounts
              are automatically rejected.
            </p>
            <form onSubmit={handleCsvPreview} className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <select
                  aria-label="CSV import kind"
                  value={importKind}
                  onChange={(e) =>
                    setImportKind(e.target.value as 'sales' | 'expenses' | 'inventory')
                  }
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5"
                >
                  <option value="expenses">Expenses CSV</option>
                  <option value="sales">Sales CSV</option>
                  <option value="inventory">Inventory CSV</option>
                </select>
                <input
                  type="file"
                  accept=".csv"
                  aria-label="Choose CSV file"
                  onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                  className="text-xs"
                />
              </div>
              <button
                type="submit"
                disabled={!csvFile}
                className="rounded-lg bg-slate-900 px-3.5 py-2 font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                Validate &amp; Preview CSV
              </button>
            </form>

            {previewResult && (
              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs space-y-2">
                {previewResult.valid ? (
                  <>
                    <div className="font-semibold text-emerald-800">
                      Validated {previewResult.valid_row_count} row(s). {previewResult.notice}
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleCsvCommit()}
                      className="rounded-lg bg-sky-700 px-3.5 py-1.5 font-semibold text-white hover:bg-sky-800"
                    >
                      Commit Import Atomically
                    </button>
                  </>
                ) : (
                  <div className="text-rose-800">
                    Validation failed: {previewResult.errors.map((e) => `Row ${e.row}: ${e.error}`).join('; ')}
                  </div>
                )}
              </div>
            )}
          </section>

          <form
            onSubmit={handleManualEntry}
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs"
          >
            <h2 className="text-sm font-bold text-slate-900">Manual Ledger Entry</h2>
            <div className="grid grid-cols-2 gap-2">
              <select
                value={entryType}
                onChange={(e) => setEntryType(e.target.value as 'sale' | 'expense')}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              >
                <option value="sale">Sale</option>
                <option value="expense">Expense</option>
              </select>
              <input
                type="date"
                value={entryDate}
                onChange={(e) => setEntryDate(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              <input
                type="number"
                min={0}
                value={entryAmount}
                onChange={(e) => setEntryAmount(Number(e.target.value))}
                placeholder="Amount (INR)"
                className="rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              {entryType === 'sale' ? (
                <select
                  value={entryChannel}
                  onChange={(e) => setEntryChannel(e.target.value as 'upi' | 'cash' | 'card')}
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5"
                >
                  <option value="upi">UPI</option>
                  <option value="cash">Cash</option>
                  <option value="card">Card</option>
                </select>
              ) : (
                <input
                  type="text"
                  value={entryNote}
                  onChange={(e) => setEntryNote(e.target.value)}
                  placeholder="Note"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              )}
            </div>
            {entryType === 'sale' && (
              <input
                type="number"
                min={1}
                value={entryUnits}
                onChange={(e) => setEntryUnits(Number(e.target.value))}
                placeholder="Units"
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
            )}
            <button
              type="submit"
              className="rounded-lg bg-sky-700 px-3.5 py-2 font-semibold text-white hover:bg-sky-800"
            >
              Record Entry &amp; Recompute Twin
            </button>
          </form>
        </div>
      )}

      {/* Rights, Export, Audit & Deletion */}
      {user && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3 text-xs">
            <h2 className="text-sm font-bold text-slate-900">
              Data Subject Rights, Export &amp; Grievance Ticket
            </h2>
            <button
              type="button"
              onClick={() => void handleExportOwnData()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 font-semibold hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Export Own Profile &amp; Consent History (JSON)
            </button>
            {exportedJson && (
              <pre className="max-h-40 overflow-auto rounded-lg bg-slate-50 p-2.5 text-[11px] border border-slate-200">
                {exportedJson}
              </pre>
            )}

            <form onSubmit={handleSubmitTicket} className="space-y-2 pt-2 border-t border-slate-100">
              <div className="font-semibold text-slate-800">Submit Rights / Grievance Request</div>
              <div className="grid grid-cols-2 gap-2">
                <select
                  value={reqType}
                  onChange={(e) =>
                    setReqType(
                      e.target.value as 'access' | 'correction' | 'erasure' | 'grievance'
                    )
                  }
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5"
                >
                  <option value="grievance">Grievance</option>
                  <option value="access">Access</option>
                  <option value="correction">Correction</option>
                  <option value="erasure">Erasure</option>
                </select>
                <input
                  type="text"
                  required
                  value={reqSubject}
                  onChange={(e) => setReqSubject(e.target.value)}
                  placeholder="Subject"
                  className="rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <textarea
                required
                value={reqDesc}
                onChange={(e) => setReqDesc(e.target.value)}
                placeholder="Describe your request (encrypted at rest)..."
                rows={2}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-1.5"
              />
              <button
                type="submit"
                className="rounded-lg bg-slate-900 px-3.5 py-1.5 font-semibold text-white"
              >
                Submit Ticket
              </button>
            </form>
            {tickets.length > 0 && (
              <div className="text-[11px] text-slate-600">
                Recent tickets: {tickets.map((t) => `${t.subject} (${t.status})`).join(', ')}
              </div>
            )}
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4 text-xs">
            <div>
              <h2 className="text-sm font-bold text-slate-900 mb-2">
                Recent Scrubbed Audit Trail (No Secrets / No Values)
              </h2>
              <div className="max-h-44 overflow-y-auto border border-slate-100 rounded-lg divide-y divide-slate-100">
                {audits.map((ev) => (
                  <div key={ev.id} className="p-2 flex justify-between gap-2">
                    <div>
                      <span className="font-mono font-semibold">{ev.event_type}</span>{' '}
                      <span className="text-slate-500">({ev.outcome})</span>
                    </div>
                    <span className="text-slate-400">{ev.created_at.slice(0, 19)}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="border-t border-slate-100 pt-3 space-y-2">
              <div className="font-bold text-rose-800 flex items-center gap-1.5">
                <Trash2 className="h-3.5 w-3.5" /> Erase Merchant Profile &amp; Derived Data
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={deletePhrase}
                  onChange={(e) => setDeletePhrase(e.target.value)}
                  placeholder={`Type: DELETE ${activeMerchant?.slug || ''}`}
                  className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
                <button
                  type="button"
                  onClick={() => void handleDeleteMerchantData()}
                  className="rounded-lg bg-rose-700 px-3 py-1.5 font-semibold text-white hover:bg-rose-800"
                >
                  Delete Data
                </button>
              </div>
            </div>

            <div className="border-t border-slate-100 pt-3 space-y-2">
              <div className="font-bold text-slate-800 flex items-center gap-1.5">
                <RotateCcw className="h-3.5 w-3.5" /> Safe Demo Reset (Seeded Records Only)
              </div>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={resetPhrase}
                  onChange={(e) => setResetPhrase(e.target.value)}
                  placeholder="Type: RESET DEMO"
                  className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5"
                />
                <button
                  type="button"
                  onClick={() => void handleResetDemo()}
                  className="rounded-lg border border-slate-300 px-3 py-1.5 font-semibold hover:bg-slate-50"
                >
                  Reset Demo
                </button>
              </div>
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
