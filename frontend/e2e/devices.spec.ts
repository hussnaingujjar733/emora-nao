import { expect, test } from '@playwright/test';

type Capture = {
  constraints: MediaStreamConstraints;
  tracks: MediaStreamTrack[];
};

declare global {
  interface Window {
    emoraCaptures: Capture[];
  }
}

test('selects local devices, closes camera tracks and captures only the chosen microphone', async ({ context, page }) => {
  await context.grantPermissions(['camera', 'microphone']);
  await page.addInitScript(() => {
    const media = navigator.mediaDevices;
    const capture = media.getUserMedia.bind(media);
    window.emoraCaptures = [];
    media.enumerateDevices = async () => [
      { kind: 'audioinput', deviceId: 'desk-mic', label: 'Desk microphone' },
      { kind: 'audioinput', deviceId: 'usb-mic', label: 'USB microphone' },
      { kind: 'videoinput', deviceId: 'built-in', label: 'Built-in camera' },
      { kind: 'videoinput', deviceId: 'usb-camera', label: 'USB camera' },
    ] as MediaDeviceInfo[];
    media.getUserMedia = async constraints => {
      // Chromium supplies one fixture per device kind. Record the original input selection.
      const request = { ...constraints };
      if (typeof request.audio === 'object') request.audio = { ...request.audio, deviceId: undefined };
      if (typeof request.video === 'object') request.video = { ...request.video, deviceId: undefined };
      let stream: MediaStream;
      if (constraints.video && constraints.audio === false) {
        stream = document.createElement('canvas').captureStream(1);
      } else if (typeof constraints.audio === 'object') {
        const audio = new AudioContext();
        const destination = audio.createMediaStreamDestination();
        const oscillator = audio.createOscillator();
        const gain = audio.createGain();
        gain.gain.value = 0.05;
        oscillator.connect(gain).connect(destination);
        oscillator.start();
        await audio.resume();
        const track = destination.stream.getAudioTracks()[0];
        const stop = track.stop.bind(track);
        track.stop = () => {
          stop();
          void audio.close();
        };
        stream = destination.stream;
      } else {
        stream = await capture(request);
      }
      window.emoraCaptures.push({ constraints, tracks: stream.getTracks() });
      return stream;
    };
  });
  await page.goto('/');
  await page.getByText('Microphone and camera', { exact: true }).click();
  await page.getByRole('combobox', { name: 'Microphone', exact: true }).selectOption('usb-mic');
  await page.getByRole('combobox', { name: 'Camera', exact: true }).selectOption('usb-camera');
  await expect.poll(() => page.evaluate(() => window.emoraCaptures.length)).toBe(0);

  await page.getByRole('button', { name: 'Show my camera' }).click();
  await expect(page.getByText('Camera preview stays on this device.')).toBeVisible();
  await expect(page.getByLabel('Local webcam preview')).toBeVisible();
  expect(await page.evaluate(() => window.emoraCaptures[0].constraints)).toMatchObject({
    video: { deviceId: { exact: 'usb-camera' } }, audio: false,
  });
  await page.getByRole('combobox', { name: 'Camera', exact: true }).selectOption('built-in');
  await expect.poll(() => page.evaluate(() => window.emoraCaptures.length)).toBe(2);
  expect(await page.evaluate(() => window.emoraCaptures[0].tracks[0].readyState)).toBe('ended');
  expect(await page.evaluate(() => window.emoraCaptures[1].constraints.video)).toMatchObject({
    deviceId: { exact: 'built-in' },
  });
  await page.getByText('Microphone and camera', { exact: true }).click();
  await expect.poll(() => page.evaluate(() => window.emoraCaptures[1].tracks[0].readyState)).toBe('ended');

  await page.getByRole('button', { name: 'Record voice' }).click();
  await expect(page.getByRole('status', { name: 'Microphone status' })).toHaveText('recording');
  expect(await page.evaluate(() => window.emoraCaptures[2].constraints.audio)).toMatchObject({
    deviceId: { exact: 'usb-mic' },
  });
  await page.getByRole('button', { name: 'Cancel recording' }).click();
  await expect.poll(() => page.evaluate(() => window.emoraCaptures[2].tracks[0].readyState)).toBe('ended');
});

test('a late camera permission result releases the stream after the preview is closed', async ({ context, page }) => {
  await context.grantPermissions(['camera']);
  await page.addInitScript(() => {
    const media = navigator.mediaDevices;
    const capture = media.getUserMedia.bind(media);
    let resume: () => void;
    const gate = new Promise<void>(resolve => { resume = resolve; });
    document.addEventListener('release-camera', () => resume(), { once: true });
    window.emoraCaptures = [];
    media.getUserMedia = async constraints => {
      await gate;
      const stream = constraints.video && constraints.audio === false
        ? document.createElement('canvas').captureStream(1)
        : await capture(constraints);
      window.emoraCaptures.push({ constraints, tracks: stream.getTracks() });
      return stream;
    };
  });
  await page.goto('/');
  await page.getByText('Microphone and camera', { exact: true }).click();
  await page.getByRole('button', { name: 'Show my camera' }).click();
  await expect(page.getByText('Opening camera…')).toBeVisible();
  await page.getByRole('button', { name: 'Turn off my camera' }).click();
  await page.evaluate(() => document.dispatchEvent(new Event('release-camera')));
  await expect.poll(() => page.evaluate(() => window.emoraCaptures[0]?.tracks[0].readyState)).toBe('ended');
  await expect(page.getByLabel('Local webcam preview')).toHaveCount(0);
});

test('expression model failure keeps the webcam local and text interaction available', async ({ context, page }) => {
  await page.addInitScript(() => {
    navigator.mediaDevices.getUserMedia = async () => new MediaStream();
  });
  await page.route('https://cdn.jsdelivr.net/**', route => route.abort());
  await page.route('https://storage.googleapis.com/**', route => route.abort());
  let interaction: Record<string, unknown> | undefined;
  await page.route('**/api/interactions', async route => {
    interaction = route.request().postDataJSON();
    await route.continue();
  });
  await page.goto('/');
  await page.getByText('Microphone and camera', { exact: true }).click();
  await page.getByRole('button', { name: 'Show my camera' }).click();
  await expect(page.getByLabel('Local webcam preview')).toBeVisible();
  await page.getByRole('checkbox', { name: 'Use local expression cues' }).check();
  await expect(page.getByRole('alert')).toContainText('Camera preview is still available');
  await page.getByRole('textbox', { name: 'Your message' }).fill('I passed my exam!');
  await page.getByRole('button', { name: 'Send' }).click();
  await expect(page.getByRole('log')).toContainText('wonderful news');
  expect(interaction?.visual_cue).toBeNull();
  expect(interaction).not.toHaveProperty('image');
  expect(interaction).not.toHaveProperty('video');
});
