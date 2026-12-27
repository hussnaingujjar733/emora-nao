import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

test('shows demo dialogue, expression, mock execution and correction', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByText('API online')).toBeVisible();
  await expect(page.getByText('DETERMINISTIC DEMO', { exact: true })).toBeVisible();
  await expect(page.getByRole('note')).toHaveText('DEMO MODE — NOT FOR PARTICIPANT DATA');
  await expect(page.locator('canvas')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Launch live NAO in Codespaces' }))
    .toHaveAttribute('href', /README\.md#launch-live-nao-in-codespaces$/);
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
  await expect(telemetry.getByText('sadness → relief')).toBeVisible();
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
  const rows = await response.text();
  expect(rows).toContain('demo,exam-repair-v1,C,');
  expect(rows).toContain('mean_backend_response_ms,mean_llm_inference_ms,mean_end_to_end_ms');
  await expect(lab.getByText('Mean backend response', { exact: true })).toHaveCount(3);
  await expect(lab.getByText('Mean turn to first playback completion', { exact: true })).toHaveCount(3);
});

test('runs a reference comparison without changing the open conversation', async ({ page }) => {
  await page.goto('/');
  const conversation = page.getByRole('log', { name: 'Conversation transcript' });
  await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(conversation.getByText(/wonderful news/)).toBeVisible();
  const lab = page.getByRole('region', { name: 'Experiment Studio' });
  await lab.getByRole('button', { name: 'Run all conditions' }).click();
  await expect(lab.getByRole('status')).toHaveText('Reference comparison complete');
  await expect(lab.getByRole('heading', { name: 'C · Adaptive' })).toBeVisible();
  await expect(conversation.getByText(/wonderful news/)).toHaveCount(1);
  await expect(conversation.getByText('Actually, I’m relieved!', { exact: true })).toHaveCount(0);
  const url = await lab.getByRole('link', { name: 'Comparison JSON' }).getAttribute('href');
  const report = await (await page.request.get(url!)).json();
  expect(report.mode).toBe('demo');
  expect(report.scenario_version).toBe('v1');
  expect(report.runs.C.summary.playback_runs).toBe(0);
  expect(report.runs.C.summary.mean_end_to_end_ms).toBeNull();
  expect(Object.values(report.runs).map(run => (run as { summary: { turns: number } }).summary.turns)).toEqual([3, 3, 3]);
  expect(report.runs.C.summary.repairs).toBeGreaterThan(report.runs.B.summary.repairs);
  expect(report.runs.A.session_id).not.toBe(report.runs.C.session_id);
});

test('stops a reference comparison and can start a fresh run', async ({ page }) => {
  await page.goto('/');
  let release!: () => void;
  const pending = new Promise<void>(resolve => { release = resolve; });
  const endpoint = '**/api/interactions';
  await page.route(endpoint, async route => {
    await pending;
    await route.abort().catch(() => {});
  });
  const lab = page.getByRole('region', { name: 'Experiment Studio' });
  const request = page.waitForRequest(endpoint);
  try {
    await lab.getByRole('button', { name: 'Run all conditions' }).click();
    await request;
    await lab.getByRole('button', { name: 'Stop reference run' }).click();
    await expect(lab.getByRole('status')).toHaveText('Reference comparison stopped');
    await expect(lab.getByRole('link', { name: 'Comparison JSON' })).toHaveCount(0);
  } finally {
    release();
    await page.unroute(endpoint);
  }
  await lab.getByRole('button', { name: 'Run all conditions' }).click();
  await expect(lab.getByRole('status')).toHaveText('Reference comparison complete');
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

test('checks microphone, speech and Webots and downloads separately confirmed results', async ({ context, page }) => {
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only' };
  const poll = '/api/simulator/controller/next';
  await context.grantPermissions(['microphone']);
  const clip = await readFile(new URL('../../tests/fixtures/exam.webm', import.meta.url));
  await page.route('**/api/transcriptions', async route => {
    expect(route.request().postDataBuffer()?.length).toBeGreaterThan(0);
    // Keep this diagnostic test independent of virtual microphone timing. The audio suite checks capture and decoding together.
    const response = await page.request.post('/api/transcriptions', {
      headers: { 'Content-Type': 'audio/webm' }, data: clip,
    });
    await route.fulfill({ response });
  });
  await page.addInitScript(() => {
    speechSynthesis.speak = utterance => {
      setTimeout(() => utterance.dispatchEvent(new Event('start')), 30);
      setTimeout(() => utterance.dispatchEvent(new Event('end')), 300);
    };
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Check my setup' }).click();
  const dialog = page.getByRole('dialog', { name: 'Check my setup' });
  await expect(dialog.getByRole('button', { name: 'Finish recording' })).toBeVisible();
  let job: { id: string; gesture_id: string } | null = null;
  await expect.poll(async () => {
    job ??= await (await page.request.post(poll, { headers })).json();
    return job?.gesture_id;
  }, { timeout: 20000, intervals: [250] }).toBe('JOY_01');
  await expect(dialog.getByText('Phrase matched')).toBeVisible();
  const route = '/api/simulator/controller/jobs/' + job!.id;
  expect((await page.request.post(route, { headers, data: { state: 'started' } })).status()).toBe(204);
  expect((await page.request.post(route, {
    headers, data: { state: 'completed', simulated_ms: 1440 },
  })).status()).toBe(204);
  await expect(dialog.getByText('Browser reported speech completed')).toBeVisible();
  await expect(dialog.getByText(/Simulator reported motion completed/)).toBeVisible();
  const confirmation = dialog.getByLabel('Did you hear the reply?');
  await expect(confirmation).toHaveValue('');
  await confirmation.selectOption('no');
  await dialog.getByLabel('Did NAO move around the start of speech?').selectOption('yes');
  const waiting = page.waitForEvent('download');
  await dialog.getByRole('button', { name: 'Download setup report' }).click();
  const download = await waiting;
  expect(download.suggestedFilename()).toBe('emora-setup-check.json');
  const stream = await download.createReadStream();
  let contents = '';
  for await (const chunk of stream) contents += chunk.toString();
  const report = JSON.parse(contents);
  expect(report.transcription).toBe('matched');
  expect(report.audible_speech_confirmed).toBe(false);
  expect(report.perceived_synchronization_confirmed).toBe(true);
  expect(report).not.toHaveProperty('transcript');
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(page.getByRole('log', { name: 'Conversation transcript' })).not.toContainText('I passed my exam!');
});

test('allows speech testing when microphone permission is denied and Webots is offline', async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('Denied', 'NotAllowedError'); };
    speechSynthesis.speak = utterance => {
      setTimeout(() => utterance.dispatchEvent(new Event('start')), 30);
      setTimeout(() => utterance.dispatchEvent(new Event('end')), 300);
    };
  });
  await page.route('**/api/simulator/status', route =>
    route.fulfill({ json: { enabled: false, connected: false, gesture_ids: [] } }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Check my setup' }).click();
  const dialog = page.getByRole('dialog', { name: 'Check my setup' });
  await expect(dialog.getByRole('alert')).toContainText('Microphone permission was denied');
  await dialog.getByRole('button', { name: 'Continue with playback' }).click();
  await expect(dialog.getByText('Browser reported speech completed')).toBeVisible();
  await expect(dialog.getByText(/Webots unavailable/)).toBeVisible();
  await expect(dialog.getByLabel('Did NAO move around the start of speech?')).toHaveCount(0);
});

test('shows a live Webots frame and lets the visitor switch to the browser avatar', async ({ page }) => {
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only' };
  const next = '/api/simulator/controller/next';
  await page.route('**/api/simulator/status', route =>
    route.fulfill({ json: { enabled: true, connected: true, gesture_ids: ['JOY_01'], browser_view: true } }));
  await page.route('**/api/simulator/frame.jpg', route => route.fulfill({
    contentType: 'image/svg+xml',
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="384"><rect width="640" height="384" fill="#192130"/></svg>',
  }));
  await page.goto('/');
  const viewport = page.getByRole('region', { name: 'Robot viewport' });
  const liveCamera = viewport.getByText('Live Webots camera');
  await expect(viewport.getByRole('img', { name: 'Live Webots NAO simulation' })).toBeVisible();
  await expect(liveCamera).toBeVisible();
  await page.request.post(next, { headers });
  await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  const playback = page.getByRole('status', { name: 'Webots playback' });
  await expect(playback).toContainText('queued');
  const job = await (await page.request.post(next, { headers })).json();
  expect(job.gesture_id).toBe('JOY_01');
  const route = '/api/simulator/controller/jobs/' + job.id;
  expect((await page.request.post(route, { headers, data: { state: 'started' } })).status()).toBe(204);
  expect((await page.request.post(route, { headers, data: { state: 'completed', simulated_ms: 1440 } })).status()).toBe(204);
  await expect(playback).toContainText('completed');
  await page.unroute('**/api/simulator/frame.jpg');
  await page.route('**/api/simulator/frame.jpg', route => route.fulfill({ contentType: 'image/jpeg', body: 'invalid frame' }));
  await expect(viewport.getByText('Last frame · reconnecting')).toBeVisible();
  await expect(viewport.getByRole('img', { name: 'Live Webots NAO simulation' })).toBeVisible();
  await expect(liveCamera).toHaveCount(0);
  await viewport.getByRole('button', { name: 'Show browser avatar' }).click();
  await expect(viewport.locator('canvas')).toBeVisible();
  await viewport.getByRole('button', { name: 'Show live Webots' }).click();
  await expect(viewport.getByText('Waiting for the Webots viewport…')).toBeVisible();
  await expect(liveCamera).toHaveCount(0);
});

test('enlarges the live camera and previews sadness without sending a message', async ({ page }) => {
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only', 'X-Emora-Motion-Profile': 'expressive-v2' };
  const controller = '/api/simulator/controller';
  await page.request.post(controller + '/next', { headers });
  await page.route('**/api/simulator/status', async route => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...await response.json(), browser_view: true } });
  });
  await page.route('**/api/simulator/frame.jpg', route => route.fulfill({
    contentType: 'image/svg+xml',
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="384"><rect width="640" height="384" fill="#192130"/></svg>',
  }));
  await page.goto('/');
  const viewport = page.getByRole('region', { name: 'Robot viewport' });
  await expect(viewport.getByText('Live Webots camera')).toBeVisible();
  await viewport.getByRole('button', { name: 'Enlarge robot' }).click();
  await expect(viewport.getByRole('button', { name: 'Restore layout' })).toHaveAttribute('aria-pressed', 'true');
  const controls = viewport.getByRole('group', { name: 'Preview NAO gestures' });
  const queued = page.waitForResponse(item => new URL(item.url()).pathname === '/api/simulator/previews');
  await controls.getByRole('button', { name: 'Sadness' }).click();
  expect((await queued).status()).toBe(201);
  await expect(controls.getByRole('button', { name: 'Joy' })).toBeDisabled();
  const job = await (await page.request.post(controller + '/next', { headers })).json();
  expect(job.gesture_id).toBe('SADNESS_01');
  const report = controller + '/jobs/' + job.id;
  expect((await page.request.post(report, { headers, data: { state: 'started' } })).status()).toBe(204);
  expect((await page.request.post(report, { headers, data: { state: 'completed', simulated_ms: 1984 } })).status()).toBe(204);
  await expect(viewport.getByRole('status', { name: 'Webots playback' })).toContainText('completed');
  await expect(controls.getByRole('button', { name: 'Joy' })).toBeEnabled();
  await expect(viewport.getByText('PREVIEW EXPRESSION', { exact: true })).toBeVisible();
  await expect(viewport.getByText('SADNESS_01', { exact: true })).toBeVisible();
  await expect(page.getByText('Start a conversation', { exact: true })).toBeVisible();
  await viewport.getByRole('button', { name: 'Restore layout' }).click();
  await expect(viewport.getByRole('button', { name: 'Enlarge robot' })).toHaveAttribute('aria-pressed', 'false');
});

test('changes the live Webots camera and restores its default view', async ({ page }) => {
  await page.route('**/api/simulator/status', route =>
    route.fulfill({ json: { enabled: true, connected: true, gesture_ids: [], browser_view: true, camera_controls: true } }));
  await page.route('**/api/simulator/frame.jpg', route => route.fulfill({
    contentType: 'image/svg+xml',
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="384"><rect width="640" height="384" fill="#192130"/></svg>',
  }));
  let camera: { view: { yaw: number; pitch: number; zoom: number } | null } = { view: null };
  let fail = true;
  await page.route('**/api/simulator/camera', async route => {
    if (route.request().method() === 'GET') return route.fulfill({ json: camera });
    if (fail) return route.fulfill({ status: 503 });
    camera = route.request().postDataJSON();
    await route.fulfill({ status: 204 });
  });
  await page.goto('/');
  const controls = page.getByRole('group', { name: 'Webots camera' });
  await controls.getByRole('button', { name: 'Close-up' }).click();
  await expect(controls.getByRole('status')).toContainText('Could not move the Webots camera');
  fail = false;
  await controls.getByRole('button', { name: 'Front' }).click();
  await expect.poll(() => camera.view).toEqual({ yaw: 0, pitch: 10, zoom: 1 });
  await expect(controls.getByRole('status')).toHaveCount(0);
  await controls.getByRole('slider', { name: 'Orbit angle' }).press('ArrowRight');
  await controls.getByRole('slider', { name: 'Zoom' }).press('ArrowRight');
  await expect.poll(() => camera.view).toEqual({ yaw: 1, pitch: 10, zoom: 1.05 });
  await page.reload();
  await expect(controls.getByRole('slider', { name: 'Zoom' })).toHaveValue('1.05');
  await controls.getByRole('button', { name: 'Three-quarter' }).click();
  await expect.poll(() => camera.view).toBeNull();
  await expect(page.getByRole('img', { name: 'Live Webots NAO simulation' })).toBeVisible();
  await page.getByRole('button', { name: 'Show browser avatar' }).click();
  await expect(controls).toHaveCount(0);
});

test('saves and mirrors a mixed arm and hand timeline, then stops an acknowledged voice command', async ({ page }) => {
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only', 'X-Emora-Motion-Profile': 'expressive-v2' };
  const simulator = '/api/simulator';
  const next = simulator + '/controller/next';
  const reading = { joints: [{ name: 'HeadYaw', position: 0.12, target: 0.14, minimum: -2, maximum: 2 }] };
  await page.request.post(next, { headers, data: reading });
  await page.route('**/api/simulator/status', async route => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...await response.json(), browser_view: true } });
  });
  await page.route('**/api/simulator/frame.jpg', route => route.fulfill({
    contentType: 'image/svg+xml',
    body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="384"><rect width="640" height="384" fill="#192130"/></svg>',
  }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Motion Studio', exact: true }).click();
  const studio = page.getByRole('region', { name: 'Motion Studio' });
  await expect(studio.getByText('1 actuators online')).toBeVisible();
  const group = studio.getByRole('group', { name: 'Pose joint group' });
  const slider = (axis: string) => studio.getByRole('slider', { name: axis + ' offset' });
  const offset = slider('HeadYaw');
  await offset.press('ArrowRight');
  await group.getByRole('button', { name: 'Left arm' }).click();
  await slider('LElbowYaw').press('End');
  await slider('LElbowRoll').press('Home');
  await slider('LWristYaw').press('End');
  await slider('LHandGrip').press('End');
  await studio.getByRole('button', { name: 'Add pose' }).click();
  await studio.getByRole('button', { name: 'Mirror pose' }).click();
  await group.getByRole('button', { name: 'Right arm' }).click();
  await expect(slider('RElbowRoll')).toHaveValue('0.7');
  await expect(slider('RWristYaw')).toHaveValue('-0.65');
  await expect(slider('RHandGrip')).toHaveValue('0.45');
  await studio.getByRole('textbox', { name: 'Clip name' }).fill('Mirrored arm poses');
  await studio.getByRole('button', { name: 'Save clip' }).click();
  await expect(studio.getByText('Saved in this browser.')).toBeVisible();

  await page.request.post(next, { headers, data: reading });
  await page.reload();
  await page.getByRole('button', { name: 'Motion Studio', exact: true }).click();
  await studio.getByRole('combobox', { name: 'Load saved clip' }).selectOption('Mirrored arm poses');
  await expect(offset).toHaveValue('0.01');
  await studio.getByRole('button', { name: 'Pose 2' }).click();
  await expect(offset).toHaveValue('-0.01');
  await group.getByRole('button', { name: 'Right arm' }).click();
  await expect(slider('RElbowYaw')).toHaveValue('-0.55');
  await expect(slider('RHandGrip')).toHaveValue('0.45');
  await page.request.post(next, { headers, data: reading });
  const poseResponse = page.waitForResponse(item => new URL(item.url()).pathname === simulator + '/poses');
  await studio.getByRole('button', { name: 'Preview in Webots' }).click();
  expect((await poseResponse).status()).toBe(201);
  const pose = await (await page.request.post(next, { headers, data: reading })).json();
  expect(pose).toMatchObject({ gesture_id: 'CUSTOM_POSE', pose: { frames: [
    { HeadYaw: 0.01, LElbowYaw: 0.55, LElbowRoll: -0.7, LWristYaw: 0.65, LHandGrip: 0.45 },
    { HeadYaw: -0.01, RElbowYaw: -0.55, RElbowRoll: 0.7, RWristYaw: -0.65, RHandGrip: 0.45 },
  ] } });
  const poseReport = simulator + '/controller/jobs/' + pose.id;
  await page.request.post(poseReport, { headers, data: { state: 'started' } });
  await page.request.post(poseReport, { headers, data: { state: 'completed', simulated_ms: 1632 } });
  const playback = page.getByRole('status', { name: 'Webots playback' });
  await expect(playback).toContainText('completed');

  await studio.getByRole('button', { name: 'Voice commands' }).click();
  await studio.getByRole('button', { name: 'Bend your left knee a little' }).click();
  const commandResponse = page.waitForResponse(item => new URL(item.url()).pathname === simulator + '/commands');
  await studio.getByRole('button', { name: 'Move NAO' }).click();
  const { id } = await (await commandResponse).json();
  const command = await (await page.request.post(next, { headers, data: reading })).json();
  expect(command.gesture_id).toBe('BEND_LEFT_KNEE');
  const commandReport = simulator + '/controller/jobs/' + id;
  await page.request.post(commandReport, { headers, data: { state: 'started' } });
  const cancelled = page.waitForResponse(item => new URL(item.url()).pathname === simulator + '/previews/' + id + '/cancel');
  await page.getByRole('button', { name: 'Stop motion' }).click();
  expect((await cancelled).status()).toBe(204);
  await expect(playback).toContainText('cancelling');
  await page.request.post(commandReport, { headers, data: { state: 'cancelled', simulated_ms: 256 } });
  await expect(studio.getByRole('status', { name: 'Command result' })).toHaveText('Motion stopped · Webots confirmed');
});

test('saves a linked leg pose and requires confirmation for a recorded clip request', async ({ context, page }) => {
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only', 'X-Emora-Motion-Profile': 'expressive-v2' };
  const simulator = '/api/simulator';
  const next = simulator + '/controller/next';
  const reading = {
    joints: [{ name: 'LKneePitch', position: 0, target: 0, minimum: -0.09, maximum: 2 }],
    balance: { roll: 0, pitch: 0, left_force: 24, right_force: 24, stable: true },
  };
  await context.grantPermissions(['microphone']);
  await page.request.post(next, { headers, data: reading });
  await page.route('**/api/simulator/status', async route => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...await response.json(), browser_view: true } });
  });
  await page.route('**/api/transcriptions', async route => {
    expect(route.request().postDataBuffer()?.length).toBeGreaterThan(0);
    await route.fulfill({ json: { text: 'Play my greeting!', audio_ms: 1000, transcription_ms: 30 } });
  });
  let launches = 0;
  page.on('request', request => {
    if (new URL(request.url()).pathname === simulator + '/poses' && request.method() === 'POST') launches++;
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Motion Studio', exact: true }).click();
  const studio = page.getByRole('region', { name: 'Motion Studio' });
  await studio.getByRole('button', { name: 'Legs', exact: true }).click();
  await expect(studio.getByRole('status', { name: 'Leg balance' })).toHaveText('Both feet supported');
  await studio.getByRole('slider', { name: 'LegKneePitch offset' }).press('End');
  await studio.getByRole('slider', { name: 'LegHipPitch offset' }).press('ArrowRight');
  await expect(studio.getByRole('slider', { name: 'LegAnklePitch offset' })).toHaveValue('-0.165');
  await studio.getByRole('textbox', { name: 'Clip name' }).fill('Greeting');
  await studio.getByRole('button', { name: 'Save clip' }).click();
  await expect(studio.getByText('Saved in this browser.')).toBeVisible();

  await page.request.post(next, { headers, data: reading });
  await page.reload();
  await page.getByRole('button', { name: 'Motion Studio', exact: true }).click();
  await studio.getByRole('button', { name: 'Voice commands' }).click();
  await studio.getByRole('textbox', { name: 'Motion command' }).fill('Play my missing clip');
  await studio.getByRole('button', { name: 'Review clip' }).click();
  await expect(studio.getByRole('status', { name: 'Command result' })).toContainText('saved in this browser');
  await studio.getByRole('checkbox', { name: 'Run recognized commands' }).check();
  await studio.getByRole('button', { name: 'Record command' }).click();
  await expect(studio.getByRole('status', { name: 'Command microphone' })).toHaveText('recording');
  // Give MediaRecorder a complete chunk from Chromium's prerecorded microphone before stopping.
  await page.waitForTimeout(800);
  await studio.getByRole('button', { name: 'Transcribe command' }).click();
  const confirmation = studio.getByRole('group', { name: 'Confirm saved clip' });
  await expect(confirmation.getByText('Greeting', { exact: true })).toBeVisible();
  await expect(confirmation.getByText('1 keyframe · 1.6 s')).toBeVisible();
  expect(launches).toBe(0);
  await confirmation.getByRole('button', { name: 'Cancel replay' }).click();
  await expect(confirmation).toHaveCount(0);
  expect(launches).toBe(0);
  await studio.getByRole('button', { name: 'Review clip' }).click();
  await page.request.post(next, { headers, data: reading });
  const queued = page.waitForResponse(item => new URL(item.url()).pathname === simulator + '/poses');
  await confirmation.getByRole('button', { name: 'Confirm playback' }).click();
  expect((await queued).status()).toBe(201);
  expect(launches).toBe(1);
  const pose = await (await page.request.post(next, { headers, data: reading })).json();
  expect(pose).toMatchObject({
    gesture_id: 'CUSTOM_POSE',
    pose: { frames: [{ LegKneePitch: 0.32, LegHipPitch: -0.155, LegAnklePitch: -0.165 }] },
  });
  const report = simulator + '/controller/jobs/' + pose.id;
  await page.request.post(report, { headers, data: { state: 'started' } });
  await page.request.post(report, { headers, data: { state: 'completed', simulated_ms: 1632 } });
  await expect(studio.getByRole('status', { name: 'Command result' })).toHaveText('Greeting replayed · Webots confirmed');
});

test('selects a wrist and linked knee controls from the live joint overlay', async ({ context, page }) => {
  await context.grantPermissions(['microphone']);
  await page.addInitScript(() => {
    const capture = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async constraints => {
      const stream = await capture(constraints);
      for (const track of stream.getAudioTracks()) {
        const stop = track.stop.bind(track);
        track.stop = () => {
          stop();
          document.body.dataset.overlayMicStopped = 'yes';
        };
      }
      return stream;
    };
  });
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only', 'X-Emora-Motion-Profile': 'expressive-v2' };
  const simulator = '/api/simulator';
  const reading = {
    joints: [
      { name: 'LWristYaw', position: 0.2, target: 0.24, minimum: -1.82, maximum: 1.82 },
      { name: 'RKneePitch', position: 0, target: 0, minimum: -0.09, maximum: 2 },
    ],
    balance: { roll: 0, pitch: 0, left_force: 24, right_force: 24, stable: true },
  };
  await page.request.post(simulator + '/controller/next', { headers, data: reading });
  await page.route('**/api/simulator/status', async route => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...await response.json(), browser_view: true } });
  });
  let projection = { LWristYaw: [0.67, 0.56], RKneePitch: [0.47, 0.73] };
  let frameId = 1;
  let framesAvailable = true;
  await page.route('**/api/simulator/frame.jpg', route => framesAvailable
    ? route.fulfill({
      contentType: 'image/svg+xml',
      body: '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="384"><rect width="640" height="384" fill="#192130"/></svg>',
      headers: { 'X-Webots-Frame': String(frameId), 'X-Webots-Joints': JSON.stringify(projection) },
    })
    : route.fulfill({ status: 503 }));
  const issued: string[] = [];
  page.on('request', request => {
    if (request.method() === 'POST' && request.url().endsWith('/poses')) issued.push(request.url());
  });
  await page.goto('/');
  const viewport = page.getByRole('region', { name: 'Robot viewport' });
  await expect(viewport.getByText('Live Webots camera')).toBeVisible();
  await expect(viewport.getByRole('group', { name: 'Robot joints' })).toHaveCount(0);
  await page.getByRole('button', { name: 'Motion Studio', exact: true }).click();
  const studio = page.getByRole('region', { name: 'Motion Studio' });
  const wrist = viewport.getByRole('button', { name: 'Select left wrist' });
  await wrist.click();
  const inspector = studio.getByRole('combobox', { name: 'Inspect a joint' });
  await expect(inspector).toHaveValue('LWristYaw');
  await expect(studio.getByText('11.5°')).toBeVisible();
  await expect(studio.getByRole('slider', { name: 'LWristYaw offset' })).toBeVisible();
  await expect(wrist).toHaveAttribute('aria-pressed', 'true');
  await studio.getByRole('button', { name: 'Voice commands' }).click();
  await studio.getByRole('button', { name: 'Record command' }).click();
  await expect(studio.getByRole('status', { name: 'Command microphone' })).toHaveText('recording');
  await viewport.getByRole('button', { name: 'Select right knee' }).press('Enter');
  await expect(page.locator('body')).toHaveAttribute('data-overlay-mic-stopped', 'yes');
  await expect(inspector).toHaveValue('RKneePitch');
  await expect(studio.getByRole('slider', { name: 'LegKneePitch offset' })).toBeVisible();
  expect(issued).toEqual([]);

  framesAvailable = false;
  await expect(viewport.getByText('Last frame · reconnecting')).toBeVisible();
  await expect(viewport.getByRole('img', { name: 'Live Webots NAO simulation' })).toBeVisible();
  await expect(wrist).toHaveCount(0);
  projection = { LWristYaw: [0.57, 0.51], RKneePitch: [0.37, 0.68] };
  frameId++;
  framesAvailable = true;
  await expect(wrist).toHaveAttribute('style', /left: 57%;/);
  const markerToggle = viewport.getByRole('button', { name: 'Joint markers' });
  await markerToggle.click();
  await expect(wrist).toHaveCount(0);
  await markerToggle.click();
  await expect(wrist).toBeVisible();
});

test('assigns a reviewed clip, keeps it after reload, and scopes it to live adaptive turns', async ({ page }) => {
  await page.addInitScript(() => {
    let current: SpeechSynthesisUtterance;
    window.speechSynthesis.speak = utterance => { current = utterance; };
    window.speechSynthesis.cancel = () => current?.dispatchEvent(new Event('end'));
    window.addEventListener('expression-clip-speech', event => {
      current.dispatchEvent(new Event((event as CustomEvent<string>).detail));
    });
  });
  const headers = { 'X-Emora-Simulator-Token': 'playwright-only', 'X-Emora-Motion-Profile': 'expressive-v2' };
  const simulator = '/api/simulator';
  const next = simulator + '/controller/next';
  const reading = { joints: [{ name: 'HeadYaw', position: 0, target: 0, minimum: -2, maximum: 2 }] };
  await page.request.post(next, { headers, data: reading });
  await page.route('**/api/simulator/status', async route => {
    const response = await route.fetch();
    await route.fulfill({ json: { ...await response.json(), browser_view: true } });
  });

  async function completeJob(expected: string) {
    const ticket = await (await page.request.post(next, { headers, data: reading })).json();
    expect(ticket.gesture_id).toBe(expected);
    const report = simulator + '/controller/jobs/' + ticket.id;
    expect((await page.request.post(report, { headers, data: { state: 'started' } })).status()).toBe(204);
    expect((await page.request.post(report, { headers, data: { state: 'completed', simulated_ms: 1600 } })).status()).toBe(204);
    return ticket;
  }

  await page.goto('/');
  const motionStudio = page.getByRole('button', { name: 'Motion Studio', exact: true });
  await motionStudio.click();
  const studio = page.getByRole('region', { name: 'Motion Studio' });
  await expect(studio.getByText('1 actuators online')).toBeVisible();
  const offset = studio.getByRole('slider', { name: 'HeadYaw offset' });
  await offset.press('End');
  await studio.getByRole('textbox', { name: 'Clip name' }).fill('Joy turn');
  await studio.getByRole('button', { name: 'Save clip' }).click();
  const assign = studio.getByRole('button', { name: 'Assign clip' });
  await expect(assign).toBeDisabled();
  const poseQueued = page.waitForResponse(item => new URL(item.url()).pathname === simulator + '/poses');
  await studio.getByRole('button', { name: 'Preview in Webots' }).click();
  expect((await poseQueued).status()).toBe(201);
  expect((await completeJob('CUSTOM_POSE')).pose.frames).toEqual([{ HeadYaw: 0.55 }]);
  await expect(assign).toBeEnabled();
  await offset.press('Home');
  await expect(assign).toBeDisabled();
  await studio.getByRole('combobox', { name: 'Load saved clip' }).selectOption('Joy turn');
  await assign.click();
  await expect(studio.getByText('Joy turn assigned to Joy.')).toBeVisible();

  await page.reload();
  const playback = page.getByRole('status', { name: 'Webots playback' });
  for (const [condition, gesture] of [['C', 'CUSTOM_POSE'], ['A', 'NEUTRAL_01'], ['B', 'NEUTRAL_01']]) {
    const selected = page.getByRole('combobox', { name: 'Condition' });
    await selected.selectOption(condition);
    await page.request.post(next, { headers, data: reading });
    const queued = page.waitForResponse(item => item.url().includes('/api/simulator/sessions/') && item.request().method() === 'POST');
    await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
    await page.getByRole('button', { name: 'Send' }).click();
    const request = await queued;
    expect(request.status()).toBe(201);
    if (condition === 'C') expect(request.request().postDataJSON().expression_clip_id).toBeTruthy();
    else expect(request.request().postDataJSON().expression_clip_id).toBeUndefined();
    await completeJob(gesture);
    await expect(playback).toContainText(condition === 'C' ? 'completed · Joy turn' : 'completed · 1600 ms');
    if (condition === 'C') {
      await expect(page.getByText('REVIEWED WEBOTS CLIP')).toBeVisible();
      const timeline = page.getByRole('list', { name: 'Playback events' });
      await page.getByRole('button', { name: 'Read reply' }).click();
      await expect(timeline).toContainText('Speech requested');
      await expect(timeline).not.toContainText('Webots gesture requested');
      const synced = page.waitForResponse(item => item.url().includes('/api/simulator/sessions/') && item.request().method() === 'POST');
      await page.evaluate(() => window.dispatchEvent(new CustomEvent('expression-clip-speech', { detail: 'start' })));
      expect((await synced).request().postDataJSON().expression_clip_id).toBe(request.request().postDataJSON().expression_clip_id);
      await completeJob('CUSTOM_POSE');
      await page.evaluate(() => window.dispatchEvent(new CustomEvent('expression-clip-speech', { detail: 'end' })));
      await expect(timeline).toContainText('Playback completed');
    }
    await page.getByRole('button', { name: 'New session' }).click();
  }

  await motionStudio.click();
  await studio.getByRole('button', { name: 'Remove Joy clip' }).click();
  await expect(studio.getByText('Joy clip removed.')).toBeVisible();
  await page.reload();
  await motionStudio.click();
  await expect(studio.getByRole('button', { name: 'Remove Joy clip' })).toHaveCount(0);
});


test('defaults to study and surfaces missing provider when demo is disabled', async ({ page }) => {
  await page.route('**/api/health', route => route.fulfill({
    json: { status: 'ok', provider: 'deterministic_demo', allow_demo: false },
  }));
  let submitted: string | undefined;
  await page.route('**/api/interactions', route => {
    submitted = route.request().postDataJSON().mode;
    return route.fulfill({
      status: 503, json: { detail: 'Study mode requires a configured LLM provider (local Qwen or OpenAI).' },
    });
  });
  await page.goto('/');
  await expect(page.getByText('STUDY · MODEL REQUIRED', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Run all conditions' })).toBeDisabled();
  await page.getByRole('textbox', { name: 'Your message' }).fill('Hello there');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('alert')).toContainText('Study mode requires a configured LLM provider');
  expect(submitted).toBe('study');
});
