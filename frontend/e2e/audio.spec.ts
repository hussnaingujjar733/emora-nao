import { expect, test, type Page } from '@playwright/test';

async function sendExam(page: Page) {
  await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('JOY_01', { exact: true })).toBeVisible();
}

test('records fixture audio, transcribes it, and submits the editable result', async ({ context, page }) => {
  await context.grantPermissions(['microphone']);
  await page.goto('/');
  await page.getByRole('button', { name: 'Record voice' }).click();
  await expect(page.getByRole('status', { name: 'Microphone status' })).toHaveText('recording');
  // Deliver the complete fixture into MediaRecorder before stopping.
  await page.waitForTimeout(2300);
  await page.getByRole('button', { name: 'Stop recording' }).click();
  await expect(page.getByRole('textbox', { name: 'Your message' })).toHaveValue('i passed my exam');
  await expect(page.getByText(/ms · offline recognition/)).toBeVisible();
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByText('JOY_01', { exact: true })).toBeVisible();
});

test('handles permission rejection and keeps text interaction available', async ({ page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => { throw new DOMException('Denied', 'NotAllowedError'); };
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Record voice' }).click();
  await expect(page.getByRole('alert')).toContainText('permission was denied');
  await sendExam(page);
});

test('cancels recording without upload and can record again', async ({ context, page }) => {
  await context.grantPermissions(['microphone']);
  let uploads = 0;
  await page.route('**/api/transcriptions', route => {
    uploads += 1;
    return route.fulfill({ json: { detail: 'Test transcription error' }, status: 422 });
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Record voice' }).click();
  await expect(page.getByRole('status', { name: 'Microphone status' })).toHaveText('recording');
  await page.getByRole('button', { name: 'Cancel recording' }).click();
  await expect(page.getByRole('status', { name: 'Microphone status' })).toHaveText('cancelled');
  await page.getByRole('button', { name: 'Record voice' }).click();
  await expect(page.getByRole('status', { name: 'Microphone status' })).toHaveText('recording');
  await page.waitForTimeout(350);
  await page.getByRole('button', { name: 'Stop recording' }).click();
  await expect(page.getByRole('alert')).toContainText('Test transcription error');
  expect(uploads).toBe(1);
  await sendExam(page);
});

test('synchronizes speech events, stops motion on interruption, and recovers', async ({ page }) => {
  await page.addInitScript(() => {
    let current: SpeechSynthesisUtterance;
    window.speechSynthesis.speak = utterance => { current = utterance; };
    window.speechSynthesis.cancel = () => current.dispatchEvent(new Event('end'));
    window.addEventListener('emora-test-speech', event => {
      current.dispatchEvent(new Event((event as CustomEvent<string>).detail));
    });
  });
  const signal = (event: string) => page.evaluate(detail => {
    window.dispatchEvent(new CustomEvent('emora-test-speech', { detail }));
  }, event);
  await page.goto('/');
  await sendExam(page);
  const events = page.getByRole('list', { name: 'Playback events' });
  await page.getByRole('button', { name: 'Read reply' }).click();
  await expect(events).toContainText('Speech requested');
  await expect(events).not.toContainText('Gesture requested');
  await signal('start');
  await expect(events).toContainText('Gesture started');
  await page.getByRole('button', { name: 'Stop audio' }).click();
  await expect(events).toContainText('Playback interrupted');
  await expect(events).not.toContainText('Speech completed');
  await expect(page.getByRole('status', { name: 'Speech status' })).toHaveText('cancelled');

  await page.getByRole('button', { name: 'Read reply' }).click();
  await signal('error');
  await expect(page.getByRole('status', { name: 'Speech status' })).toContainText('reply available as text');
  await page.getByRole('button', { name: 'Read reply' }).click();
  await signal('start');
  await expect(events).toContainText('Gesture started');
  await signal('end');
  await expect(events).toContainText('Playback completed');
  const items = await events.getByRole('listitem').allTextContents();
  const times = items.map(item => Number(item.split(' ')[0]));
  expect(times).toEqual([...times].sort((a, b) => a - b));
  expect(times[5] - times[3]).toBeGreaterThanOrEqual(1450);
  expect(items.map(item => item.replace(/^\d+ ms /, ''))).toEqual([
    'Speech requested', 'Speech started', 'Gesture requested', 'Gesture started',
    'Speech completed', 'Gesture completed', 'Playback completed',
  ]);
});

test('skips unknown gesture IDs even if the mock event says executed', async ({ page }) => {
  await page.route('**/api/interactions', async route => {
    const response = await route.fetch();
    const turn = await response.json();
    turn.gesture.id = 'JOY_01:UNREVIEWED';
    await route.fulfill({ response, json: turn });
  });
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  const events = page.getByRole('list', { name: 'Playback events' });
  await expect(events).toContainText('Gesture skipped');
  await expect(events).not.toContainText('Gesture started');
});

test('releases a microphone granted after cancellation', async ({ context, page }) => {
  await context.grantPermissions(['microphone']);
  await page.addInitScript(() => {
    const getUserMedia = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
    navigator.mediaDevices.getUserMedia = async constraints => {
      const stream = await getUserMedia(constraints);
      const track = stream.getTracks()[0];
      await new Promise<void>(resolve => window.addEventListener('emora-test-grant', () => resolve(), { once: true }));
      window.setTimeout(() => { document.body.dataset.trackState = track.readyState; });
      return stream;
    };
  });
  await page.goto('/');
  await page.getByRole('button', { name: 'Record voice' }).click();
  await expect(page.getByRole('status', { name: 'Microphone status' })).toHaveText('requesting permission');
  await page.getByRole('button', { name: 'Cancel recording' }).click();
  await expect(page.getByRole('status', { name: 'Microphone status' })).toHaveText('cancelled');
  await expect(async () => {
    await page.evaluate(() => window.dispatchEvent(new Event('emora-test-grant')));
    await expect(page.locator('body')).toHaveAttribute('data-track-state', 'ended', { timeout: 500 });
  }).toPass({ timeout: 5000 });
});

test('times out speech that never starts and keeps the text reply', async ({ page }) => {
  await page.addInitScript(() => {
    window.speechSynthesis.speak = () => {};
    window.speechSynthesis.cancel = () => {};
  });
  await page.goto('/');
  await sendExam(page);
  await page.getByRole('button', { name: 'Read reply' }).click();
  const events = page.getByRole('list', { name: 'Playback events' });
  await expect(events).toContainText('Speech did not start', { timeout: 8000 });
  await expect(events).not.toContainText('Gesture started');
  await expect(page.getByRole('log')).toContainText('wonderful news');
});

test('exports persisted playback and fixes condition for each session', async ({ page }) => {
  await page.goto('/');
  const condition = page.getByLabel('Condition');
  await condition.selectOption('B');
  await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log')).toContainText('DEMO');
  await expect(condition).toBeDisabled();
  await expect(page.getByText('NEUTRAL_01', { exact: true })).toBeVisible();
  const url = await page.getByRole('link', { name: 'JSON' }).getAttribute('href');
  expect(url).toBeTruthy();
  await expect.poll(async () => {
    const data = await (await page.request.get(url!)).json();
    expect(data.interactions[0].condition).toBe('B');
    return data.playback[0]?.outcome;
  }).toBe('completed');
  await page.getByRole('button', { name: 'New session' }).click();
  await expect(condition).toBeEnabled();
});
