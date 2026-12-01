import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  use: {
    baseURL: 'http://127.0.0.1:3000',
    launchOptions: {
      executablePath: process.env.CHROMIUM_PATH,
      args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
    },
  },
  webServer: [
    {
      command: 'EMORA_DB=$(mktemp /tmp/emora-e2e.XXXXXX) python -m uvicorn backend.main:create_app --factory --port 8765',
      cwd: '..',
      url: 'http://127.0.0.1:8765/api/health',
    },
    { command: 'npm run dev', url: 'http://127.0.0.1:3000' },
  ],
});
