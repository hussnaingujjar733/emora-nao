import { fileURLToPath } from 'node:url';
import { defineConfig } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  reporter: process.env.CI ? [['list'], ['github']] : 'list',
  use: {
    baseURL: 'http://127.0.0.1:3000',
    launchOptions: {
      executablePath: process.env.CHROMIUM_PATH,
      args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader',
        '--use-fake-device-for-media-stream',
        '--use-file-for-fake-audio-capture=' + fileURLToPath(new URL('../tests/fixtures/exam.wav', import.meta.url)) + '%noloop'],
    },
  },
  webServer: [
    {
      command: 'EMORA_ALLOW_DEMO=1 EMORA_ENABLE_PAID_API=0 EMORA_SIMULATOR_TOKEN=playwright-only EMORA_EVALUATION_STUDY_KEY=synthetic-playwright-key-only EMORA_DB=$(mktemp /tmp/emora-e2e.XXXXXX) python -m uvicorn backend.main:create_app --factory --port 8765',
      cwd: '..',
      url: 'http://127.0.0.1:8765/api/health',
    },
    { command: 'npm run dev', url: 'http://127.0.0.1:3000' },
  ],
});
