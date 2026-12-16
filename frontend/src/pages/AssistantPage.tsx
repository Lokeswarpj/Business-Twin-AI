import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bot, MicOff, Send } from 'lucide-react';
import { apiFetch } from '../api/client';
import { ConsentGateCard } from '../components/ConsentGateCard';
import { useApp } from '../context/AppContext';

interface ChatTurn {
  role: 'user' | 'assistant';
  text: string;
  assumptions?: string[];
  targetRoute?: string;
}

const QUICK_PROMPTS: Record<'en' | 'hi' | 'kn', string[]> = {
  en: [
    'Show my 30-day sales forecast',
    'Compare a ₹50,000 stock loan vs zero-loan',
    'Check my inventory reorder status',
    'Run a 30% demand drop stress test',
  ],
  hi: [
    'मेरा 30-दिन बिक्री पूर्वानुमान दिखाएं',
    '₹50,000 स्टॉक लोन बनाम बिना लोन की तुलना करें',
    'मेरा स्टॉक रीऑर्डर स्टेटस जांचें',
  ],
  kn: [
    'ನನ್ನ 30-ದಿನಗಳ ಮಾರಾಟ ಮುನ್ಸೂಚನೆ ತೋರಿಸಿ',
    '₹50,000 ಸಾಲ ಮತ್ತು ಸಾಲರಹಿತ ಯೋಜನೆ ಹೋಲಿಸಿ',
    'ನನ್ನ ದಾಸ್ತಾನು ಮರು-ಆರ್ಡರ್ ಸ್ಥಿತಿ ಪರಿಶೀಲಿಸಿ',
  ],
};

export function AssistantPage() {
  const { activeMerchantId, language, setLanguage, user, consentVersion } = useApp();
  const [input, setInput] = useState('');
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [error, setError] = useState<unknown>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    setError(null);
  }, [consentVersion]);

  const sendMessage = async (msgText: string) => {
    if (!user || !msgText.trim()) return;
    setSending(true);
    setError(null);
    setTurns((prev) => [...prev, { role: 'user', text: msgText }]);
    setInput('');
    try {
      const res = await apiFetch<{
        reply: string;
        assumptions: string[];
        target_route: string;
      }>(`/api/merchants/${activeMerchantId}/assistant`, {
        method: 'POST',
        body: JSON.stringify({ message: msgText, language }),
      });
      setTurns((prev) => [
        ...prev,
        {
          role: 'assistant',
          text: res.reply,
          assumptions: res.assumptions,
          targetRoute: res.target_route,
        },
      ]);
    } catch (err) {
      setError(err);
    } finally {
      setSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void sendMessage(input);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl sm:text-[34px] leading-tight text-slate-900">
            Deterministic Vernacular AI Assistant
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Zero external API calls or LLM arithmetic. Maps EN/HI/KN questions directly to
            consent-checked forecasting and Monte Carlo simulation engines.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-slate-600">
            <MicOff className="h-3.5 w-3.5" /> Voice disabled offline (Text fallback active)
          </span>
          <select
            aria-label="Assistant language"
            value={language}
            onChange={(e) => setLanguage(e.target.value as 'en' | 'hi' | 'kn')}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium"
          >
            <option value="en">English</option>
            <option value="hi">हिन्दी (Hindi)</option>
            <option value="kn">ಕನ್ನಡ (Kannada)</option>
          </select>
        </div>
      </div>

      {error ? <ConsentGateCard error={error} /> : null}

      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS[language].map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => void sendMessage(q)}
            className="rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-800 hover:border-teal-500 hover:bg-teal-50/40 transition-colors"
          >
            {q}
          </button>
        ))}
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4 min-h-64">
        {turns.length === 0 ? (
          <div className="text-center text-xs text-slate-500 py-10">
            Ask a question in English, Hindi, or Kannada—or click a quick prompt above.
          </div>
        ) : (
          <div className="space-y-3">
            {turns.map((turn, idx) => (
              <div
                key={idx}
                className={`rounded-xl p-3.5 text-sm ${
                  turn.role === 'user'
                    ? 'ml-auto max-w-xl bg-slate-900 text-white'
                    : 'mr-auto max-w-2xl border border-slate-200 bg-slate-50 text-slate-900'
                }`}
              >
                <div className="flex items-start gap-2">
                  {turn.role === 'assistant' && <Bot className="h-4 w-4 text-sky-700 mt-0.5 shrink-0" />}
                  <div className="space-y-1.5">
                    <div>{turn.text}</div>
                    {turn.assumptions && (
                      <div className="text-[11px] text-slate-500">
                        Assumptions: {turn.assumptions.join(' • ')}
                      </div>
                    )}
                    {turn.targetRoute && (
                      <Link
                        to={turn.targetRoute}
                        className="inline-block text-xs font-semibold text-sky-700 underline"
                      >
                        Open underlying result ({turn.targetRoute})
                      </Link>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="flex gap-2 pt-2 border-t border-slate-100">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type your question (EN / HI / KN)..."
            aria-label="Assistant message"
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-full bg-slate-900 px-5 py-2 text-sm font-semibold text-white hover:bg-slate-800 transition-colors disabled:opacity-50"
          >
            <Send className="h-4 w-4" /> Send
          </button>
        </form>
      </div>
    </div>
  );
}
