import { expect, test } from '@playwright/test';
import { readFile } from 'node:fs/promises';

test('invites a roster participant, resumes their task and exports coded responses', async ({ page }) => {
  test.setTimeout(75000);
  await page.goto('/?evaluate=research');
  await page.getByLabel('Study operator key').fill('synthetic-playwright-key-only');
  await page.getByRole('button', { name: 'Refresh roster' }).click();
  await expect(page.getByRole('row', { name: /P10 Awaiting invitation/ })).toBeVisible();
  await page.getByLabel('Participant to manage').selectOption('P10');
  await page.getByRole('button', { name: 'Create invitation' }).click();
  const invitation = await page.getByLabel('Private invitation link for P10').inputValue();
  await page.goto(invitation);
  const code = page.getByLabel('Participant code');
  await expect(code).toHaveValue('P10');
  await code.selectOption('P09');
  await page.getByRole('button', { name: 'Start or resume task' }).click();
  await expect(page.getByRole('alert')).toContainText('does not match');
  await code.selectOption('P10');
  await page.getByRole('button', { name: 'Start or resume task' }).click();
  const phase = page.locator('.evaluation-progress');
  await expect(phase).toContainText('Trial 1 of 8');
  await expect(page.getByRole('heading', { name: 'Participant roster' })).toHaveCount(0);

  async function guess(label: string) {
    await page.getByLabel('Simulated NAO gesture').evaluate((node: HTMLVideoElement) => { node.playbackRate = 8; });
    await page.getByRole('button', { name: 'Play clip', exact: true }).click();
    const option = page.getByRole('radio', { name: label, exact: true });
    await expect(option).toBeEnabled();
    await option.check();
    await page.getByRole('button', { name: 'Save response' }).click();
  }

  await guess('Neutral');
  await expect(phase).toContainText('Clip 2 of 2');
  await page.reload();
  await expect(phase).toContainText('Clip 2 of 2');
  await page.route('**/api/evaluation/runs/*/media/*', route => route.fulfill({ status: 503 }), { times: 1 });
  await page.reload();
  await expect(page.getByRole('button', { name: 'Retry clip' })).toBeVisible();
  await page.getByRole('button', { name: 'Report playback problem' }).click();
  for (let trial = 2; trial <= 8; trial++) {
    await expect(phase).toContainText(`Trial ${trial} of 8`);
    await guess('Neutral');
    await expect(phase).toContainText('Clip 2 of 2');
    await guess('Joy');
  }
  await expect(page.getByRole('heading', { name: 'Session complete' })).toBeVisible();
  await page.goto(invitation);
  await page.getByRole('button', { name: 'Start or resume task' }).click();
  await expect(page.getByRole('heading', { name: 'Session complete' })).toBeVisible();

  await page.goto('/?evaluate=research');
  await page.getByLabel('Study operator key').fill('synthetic-playwright-key-only');
  await page.getByRole('button', { name: 'Refresh roster' }).click();
  await expect(page.getByRole('row', { name: /P10 Completed 8 \/ 8/ })).toBeVisible();
  await page.getByLabel('Results source').selectOption('roster');
  const pendingExport = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export CSV' }).click();
  const csv = await readFile(await (await pendingExport).path(), 'utf8');
  expect(csv).toContain('run_id,participant_code,mode');
  expect(csv.match(/,P10,rehearsal,/g)).toHaveLength(8);
  expect(csv.trim().split(/\r?\n/)[1]).toMatch(/,2$/);
});

test('plays blinded NAO clips, resumes a trial and exports the completed rehearsal', async ({ page }) => {
  test.setTimeout(75000);
  await page.goto('/?evaluate=research');
  await expect(page.getByRole('heading', { name: 'Emotion Evaluation Studio' })).toBeVisible();
  await page.getByRole('button', { name: 'Start rehearsal' }).click();
  const link = page.getByRole('link', { name: 'Open participant view' });
  await expect(link).toHaveAttribute('href', /^\/\?evaluate=[a-f0-9-]+$/);
  const path = (await link.getAttribute('href'))!;
  await page.goto(path);

  const save = page.getByRole('button', { name: 'Save response' });
  const video = page.getByLabel('Simulated NAO gesture');
  const phase = page.locator('.evaluation-progress');
  await expect(save).toBeDisabled();
  await expect(page.getByRole('radio', { name: 'Joy' })).toBeDisabled();
  await expect(page.getByText('Confusion-aware', { exact: true })).toHaveCount(0);

  async function guess(label: string) {
    await video.evaluate((node: HTMLVideoElement) => { node.playbackRate = 8; });
    await page.getByRole('button', { name: 'Play clip', exact: true }).click();
    await expect.poll(() => video.evaluate((node: HTMLVideoElement) => node.videoWidth)).toBe(640);
    const option = page.getByRole('radio', { name: label, exact: true });
    await expect(option).toBeEnabled();
    await option.check({ timeout: 5000 });
    await page.getByLabel('Confidence (optional)').selectOption('4');
    await save.click();
  }

  for (let trial = 1; trial <= 8; trial++) {
    await expect(phase).toContainText('Trial ' + trial + ' of 8');
    await guess('Neutral');
    await expect(phase).toContainText('Clip 2 of 2');
    if (trial === 1) {
      await page.reload();
      await expect(phase).toContainText('Clip 2 of 2');
      await expect(save).toBeDisabled();
    }
    await guess('Joy');
  }
  await expect(page.getByRole('heading', { name: 'Session complete' })).toBeVisible();
  await page.goto('/?evaluate=research');
  await page.getByRole('button', { name: 'Refresh results' }).click();
  await expect(page.getByRole('row', { name: 'Fixed alternate 4 2 / 4' })).toBeVisible();
  await expect(page.getByRole('row', { name: 'Confusion-aware 4 2 / 4' })).toBeVisible();
  await page.getByText('Compare camera views').click();
  await expect(page.getByRole('heading', { name: 'Three-quarter' })).toBeVisible();
  await page.getByLabel('Confusion matrix stage').selectOption('second');
  const exported = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export CSV' }).click();
  const download = await exported;
  const csv = await readFile(await download.path(), 'utf8');
  expect(csv).toContain('manifest_sha256,assignment_seed');
  expect(csv).toContain('confusion_match');
  expect(csv.trim().split('\n')).toHaveLength(9);
});

test('flags a failed clip separately and advances without scoring a guess', async ({ page }) => {
  const started = await page.request.post('/api/evaluation/runs');
  const trial = await started.json();
  await page.route('**/api/evaluation/runs/*/media/*', route => route.fulfill({ status: 503 }));
  await page.goto('/?evaluate=' + trial.id);
  await expect(page.getByRole('button', { name: 'Retry clip' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Save response' })).toBeDisabled();
  await page.getByRole('button', { name: 'Report playback problem' }).click();
  await expect(page.locator('.evaluation-progress')).toContainText('Trial 2 of 8');
  const report = await (await page.request.get('/api/evaluation/research')).json();
  const row = report.trials.find((entry: { run_id: string }) => entry.run_id === trial.id);
  expect(row).toMatchObject({ failed_stage: 1, first_answer: null, second_answer: null });
});

test('recovers from a transient clip request failure when retrying', async ({ page }) => {
  const started = await page.request.post('/api/evaluation/runs');
  const trial = await started.json();
  let firstRequest = true;
  await page.route('**/api/evaluation/runs/*/media/*', async route => {
    if (firstRequest) {
      firstRequest = false;
      await route.fulfill({ status: 503 });
    } else {
      await route.continue();
    }
  });
  await page.goto('/?evaluate=' + trial.id);

  const video = page.getByLabel('Simulated NAO gesture');
  await expect(page.getByRole('button', { name: 'Retry clip' })).toBeVisible();
  await page.getByRole('button', { name: 'Retry clip' }).click();
  await expect.poll(() => video.evaluate((node: HTMLVideoElement) => node.videoWidth)).toBe(640);
  await expect(page.getByRole('radio', { name: 'Neutral' })).toBeEnabled();
});

test('explains when the browser does not report VP9/WebM support', async ({ page }) => {
  await page.addInitScript(() => {
    const original = HTMLMediaElement.prototype.canPlayType;
    HTMLMediaElement.prototype.canPlayType = function (type: string) {
      return type.includes('vp9') ? '' : original.call(this, type);
    };
  });
  const started = await page.request.post('/api/evaluation/runs');
  const trial = await started.json();
  await page.goto('/?evaluate=' + trial.id);
  await expect(page.getByText(/may not support the VP9\/WebM clip format/)).toBeVisible();
});

test('plays the MP4 rendition after a WebM failure and keeps the choice for clip two', async ({ page }) => {
  const trial = await (await page.request.post('/api/evaluation/runs')).json();
  await page.route('**/api/evaluation/runs/*/media/*', route =>
    new URL(route.request().url()).searchParams.get('format') === 'mp4'
      ? route.continue()
      : route.fulfill({ status: 200, contentType: 'video/webm', body: 'Invalid clip' }));
  await page.goto('/?evaluate=' + trial.id);
  const video = page.getByLabel('Simulated NAO gesture');
  await page.getByRole('button', { name: 'Play MP4 version' }).click();
  await expect(video).toHaveAttribute('src', /\?format=mp4$/);
  await expect.poll(() => video.evaluate((node: HTMLVideoElement) => node.videoWidth)).toBe(640);
  const choice = page.getByRole('radio', { name: 'Neutral', exact: true });
  await expect(choice).toBeEnabled({ timeout: 10000 });
  await choice.check();
  await page.getByRole('button', { name: 'Save response' }).click();
  await expect(page.locator('.evaluation-progress')).toContainText('Clip 2 of 2');
  await expect(video).toHaveAttribute('src', /\?format=mp4$/);
});

test('opens the two controlled speech timing videos from the researcher view', async ({ page }) => {
  await page.goto('/?evaluate=research');
  await page.getByText('Speech timing preview', { exact: true }).click();
  const clip = page.getByLabel('Speech timing video');
  await expect(page.getByRole('button', { name: '450 ms offset' })).toHaveAttribute('aria-pressed', 'true');
  await expect(clip).toHaveAttribute('src', '/api/evaluation/timing/a');
  await page.getByRole('button', { name: '1050 ms offset' }).click();
  await expect(clip).toHaveAttribute('src', '/api/evaluation/timing/b');
  await expect.poll(() => clip.evaluate((node: HTMLVideoElement) => node.videoWidth)).toBe(640);
});
