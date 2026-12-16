export interface ApiErrorDetail {
  code?: string;
  message?: string;
  missing_scopes?: string[];
  purpose?: string;
}

export class ApiError extends Error {
  status: number;
  detail: ApiErrorDetail | string;

  constructor(status: number, detail: ApiErrorDetail | string) {
    const msg =
      typeof detail === 'string'
        ? detail
        : detail.message || `API Error (${status})`;
    super(msg);
    this.status = status;
    this.detail = detail;
  }
}

let csrfTokenStore: string | null = null;
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

export function setCsrfToken(token: string | null): void {
  csrfTokenStore = token;
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const headers = new Headers(options.headers || {});
  const method = (options.method || 'GET').toUpperCase();

  if (
    method !== 'GET' &&
    method !== 'HEAD' &&
    method !== 'OPTIONS' &&
    csrfTokenStore
  ) {
    headers.set('X-CSRF-Token', csrfTokenStore);
  }

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(apiUrl(path), {
    ...options,
    headers,
    credentials: 'include',
  });

  const contentType = res.headers.get('content-type') || '';
  if (!res.ok) {
    if (contentType.includes('application/json')) {
      const errJson = await res.json();
      throw new ApiError(res.status, errJson.detail ?? errJson.message ?? 'Request failed');
    }
    throw new ApiError(res.status, await res.text());
  }

  if (contentType.includes('application/json')) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}
