import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import i18n from './i18n';
import App from './App';
import { ConsentGateCard } from './components/ConsentGateCard';
import { ApiError } from './api/client';

describe('Business Twin AI Frontend', () => {
  beforeEach(async () => {
    await i18n.changeLanguage('en');
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 401,
        headers: new Headers({ 'content-type': 'application/json' }),
        json: async () => ({ detail: 'Authentication required' }),
      })
    );
  });

  it('renders non-affiliation demo banner and login form', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>
    );

    expect(
      screen.getByText(/Independent hackathon prototype/i)
    ).toBeInTheDocument();
    expect(await screen.findByText(/Local Demo Sign-In/i)).toBeInTheDocument();
  });

  it('switches UI language between English, Hindi, and Kannada', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>
    );

    const langSelect = await screen.findByLabelText(/Select language/i);
    fireEvent.change(langSelect, { target: { value: 'hi' } });
    await waitFor(() => {
      expect(screen.getAllByText(/बिज़नेस ट्विन AI/i).length).toBeGreaterThan(0);
    });

    fireEvent.change(langSelect, { target: { value: 'kn' } });
    await waitFor(() => {
      expect(screen.getAllByText(/ಬಿಸಿನೆಸ್ ಟ್ವಿನ್ AI/i).length).toBeGreaterThan(0);
    });
  });

  it('toggles AI-Off ablation button in header', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <App />
      </MemoryRouter>
    );
    const toggle = await screen.findByText(/ML Forecast: ON/i);
    fireEvent.click(toggle);
    expect(screen.getByText(/AI-Off Ablation/i)).toBeInTheDocument();
  });

  it('renders ConsentGateCard when CONSENT_REQUIRED ApiError is passed', () => {
    const err = new ApiError(403, {
      code: 'CONSENT_REQUIRED',
      message: 'Consent required',
      missing_scopes: ['sales_forecast'],
      purpose: 'Forecast sales',
    });
    render(
      <MemoryRouter>
        <ConsentGateCard error={err} />
      </MemoryRouter>
    );
    expect(screen.getByText(/sales_forecast/i)).toBeInTheDocument();
    expect(screen.getByText(/Manage Consent in Privacy Centre/i)).toBeInTheDocument();
  });
});
