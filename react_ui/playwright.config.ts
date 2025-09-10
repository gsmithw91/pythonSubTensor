import { defineConfig, devices } from '@playwright/test';

const useWebServer = process.env.PW_NO_WEBSERVER !== '1';

export default defineConfig({
  testDir: './tests/e2e',
  fullyParallel: true,
  retries: 0,
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:3000',
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    video: 'retain-on-failure',
  },
  webServer: useWebServer
    ? {
        command: 'npm start',
        cwd: __dirname,
        port: 3000,
        reuseExistingServer: true,
        timeout: 120_000,
        env: { REACT_APP_DISABLE_SOCKET: '1', REACT_APP_DISABLE_API: '1' },
      }
    : undefined,
  projects: [
    { name: 'chromium', use: { ...devices['Desktop Chrome'] } },
  ],
});
