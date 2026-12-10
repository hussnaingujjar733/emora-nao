import { expect, test } from '@playwright/test';

test('shows demo dialogue, expression, mock execution and correction', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('API online')).toBeVisible();
  await expect(page.getByText('DETERMINISTIC DEMO', { exact: true })).toBeVisible();
  await expect(page.locator('canvas')).toBeVisible();
  const field = page.getByRole('textbox', { name: 'Your message' });
  const reply = page.getByRole('log', { name: 'Conversation transcript' });
  const telemetry = page.getByRole('region', { name: 'Latest interaction metrics' });

  await field.fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(reply.getByText(/wonderful news/)).toBeVisible();
  await expect(page.getByText('JOY_01', { exact: true })).toBeVisible();
  await expect(telemetry.getByText('joy', { exact: true })).toBeVisible();
  await expect(telemetry.getByText('executed', { exact: true })).toBeVisible();
  await expect(telemetry.getByText(/\d+\.\d ms/)).toBeVisible();

  await field.fill('I failed my exam.');
  await field.press('Enter');
  await expect(reply.getByText(/sounds disappointing/)).toBeVisible();
  await expect(page.getByText('CONCERN_01', { exact: true })).toBeVisible();
  await expect(telemetry.getByText('sadness', { exact: true })).toBeVisible();

  await field.fill("Actually, I’m relieved!");
  await field.press('Enter');
  await expect(reply.getByText(/glad you feel relieved/)).toBeVisible();
  await expect(telemetry.getByText('sadness → joy')).toBeVisible();
});

test('runs a versioned scenario in A/B/C and restores its comparison after reload', async ({ page }) => {
  await page.goto('/');
  const lab = page.getByRole('region', { name: 'Experiment Studio' });
  for (const [condition, name] of [['A', 'Scripted'], ['B', 'Neutral'], ['C', 'Adaptive']]) {
    await lab.getByRole('button', { name: condition + ' · ' + name }).click();
    for (let index = 0; index < 3; index++) {
      if (index) {
        await expect(lab.getByText('Prompt ' + (index + 1) + ' of 3')).toBeVisible();
        await lab.getByRole('button', { name: 'Load next prompt' }).click();
      }
      await page.getByRole('button', { name: 'Send' }).click();
    }
    await expect(lab.getByText('Run complete')).toBeVisible();
  }
  await page.reload();
  await lab.getByRole('button', { name: 'Compare A / B / C' }).click();
  await expect(lab.getByRole('heading', { name: 'C · Adaptive' })).toBeVisible();
  await expect(lab.getByText('relieved', { exact: false })).toHaveCount(0);
  await expect(lab.getByText(/joy → joy · correction/)).toBeVisible();
  const csv = await lab.getByRole('link', { name: 'Comparison CSV' }).getAttribute('href');
  expect(csv).toBeTruthy();
  const response = await page.request.get(csv!);
  expect(response.ok()).toBeTruthy();
  expect(await response.text()).toContain('demo,exam-repair-v1,C,');
});

test('plays a recorded turn in Webots through the controller API', async ({ page }) => {
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only' };
  const poll = '/api/simulator/controller/next';
  await page.request.post(poll, { headers });
  await page.goto('/');
  const simulator = page.getByRole('region', { name: 'Webots NAO' });
  await expect(simulator.getByText('Virtual controller connected')).toBeVisible();
  await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  await simulator.getByRole('button', { name: 'Play in Webots' }).click();
  await expect(simulator.getByRole('status')).toContainText('queued');
  const job = await (await page.request.post(poll, { headers })).json();
  expect(job.gesture_id).toBe('JOY_01');
  const route = '/api/simulator/controller/jobs/' + job.id;
  expect((await page.request.post(route, { headers, data: { state: 'started' } })).status()).toBe(204);
  expect((await page.request.post(route, {
    headers, data: { state: 'completed', simulated_ms: 1440 },
  })).status()).toBe(204);
  await expect(simulator.getByRole('status')).toContainText('completed · 1440 ms simulated');
});

test('queues Webots on speech start and exports correlated timing', async ({ page }) => {
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only' };
  const poll = '/api/simulator/controller/next';
  await page.addInitScript(() => {
    let current: SpeechSynthesisUtterance;
    window.speechSynthesis.speak = utterance => { current = utterance; };
    window.speechSynthesis.cancel = () => {};
    window.addEventListener('emora-test-speech', event => {
      current.dispatchEvent(new Event((event as CustomEvent<string>).detail));
    });
  });
  const speechEvent = (detail: string) => page.evaluate(value => {
    window.dispatchEvent(new CustomEvent('emora-test-speech', { detail: value }));
  }, detail);
  await page.goto('/');
  const simulator = page.getByRole('region', { name: 'Webots NAO' });
  await page.getByRole('textbox', { name: 'Your message' }).fill('Great, I failed my exam again.');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('Clarification requested', { exact: true })).toBeVisible();

  await page.request.post(poll, { headers });
  await simulator.getByRole('button', { name: 'Speak and move in Webots' }).click();
  expect(await (await page.request.post(poll, { headers })).json()).toBeNull();
  await speechEvent('start');
  await expect(simulator.getByRole('status')).toContainText('queued');
  const job = await (await page.request.post(poll, { headers })).json();
  expect(job.gesture_id).toBe('NEUTRAL_01');
  const route = '/api/simulator/controller/jobs/' + job.id;
  expect((await page.request.post(route, { headers, data: { state: 'started' } })).status()).toBe(204);
  await expect(page.getByRole('list', { name: 'Playback events' })).toContainText('Webots start observed');
  await speechEvent('end');
  expect((await page.request.post(route, {
    headers, data: { state: 'completed', simulated_ms: 640 },
  })).status()).toBe(204);
  await expect(page.getByRole('list', { name: 'Playback events' })).toContainText('Playback completed');
  const url = await page.getByRole('link', { name: 'JSON', exact: true }).getAttribute('href');
  await expect.poll(async () => {
    const { playback } = await (await page.request.get(url!)).json();
    const browser = playback.find((item: { mode: string }) => item.mode === 'speech_webots');
    const webots = playback.find((item: { mode: string }) => item.mode === 'webots');
    if (!browser || !webots) return false;
    expect(webots.speech_run_id).toBe(browser.run_id);
    expect(webots.elapsed_ms).toBe(640);
    expect(webots.queue_to_start_ms).toBeGreaterThanOrEqual(0);
    expect(browser.speech_end_ms).toBeGreaterThanOrEqual(browser.speech_start_ms);
    expect(browser.gesture_start_ms).toBeGreaterThanOrEqual(browser.speech_start_ms);
    return true;
  }).toBe(true);
});
