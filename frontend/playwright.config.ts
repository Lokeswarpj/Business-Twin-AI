import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 150_000,
  expect: { timeout: 20_000 },
  fullyParallel: false,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL: 'http://127.0.0.1:5179',
    headless: true,
    trace: 'retain-on-failure',
  },
  webServer: [
    {
      command:
        '..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010',
      cwd: '../backend',
      url: 'http://127.0.0.1:8010/api/health',
      reuseExistingServer: false,
      timeout: 60_000,
      env: {
        APP_PORT: '8010',
        FRONTEND_ORIGIN: 'http://127.0.0.1:5179',
        CORS_ORIGINS: 'http://127.0.0.1:5179,http://localhost:5179',
      },
    },
    {
      command: 'npm.cmd run dev -- --host 127.0.0.1 --port 5179',
      url: 'http://127.0.0.1:5179',
      reuseExistingServer: false,
      timeout: 60_000,
      env: {
        VITE_API_TARGET: 'http://127.0.0.1:8010',
      },
    },
  ],
});
