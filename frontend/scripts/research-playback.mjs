export async function readJson(response) {
  if (!response.ok()) throw new Error(`HTTP ${response.status()} for ${new URL(response.url()).pathname}`);
  return response.json();
}

export function instrumentSpeech() {
  speechSynthesis.speak = utterance => {
    setTimeout(() => utterance.dispatchEvent(new Event('start')), 30);
    setTimeout(() => utterance.dispatchEvent(new Event('end')), 1000);
  };
}

export async function playCombined(page, turn) {
  const path = `/api/simulator/sessions/${turn.session_id}/interactions/${turn.interaction_id}`;
  const [response] = await Promise.all([
    page.waitForResponse(item => item.request().method() === 'POST'
      && new URL(item.url()).pathname === path
      && Boolean(item.request().postDataJSON()?.speech_run_id)),
    page.getByRole('button', { name: 'Speak and move in Webots' }).click(),
  ]);
  return readJson(response);
}

export async function linkedPlayback(page, turn, job, timeoutMs = 8000) {
  const deadline = Date.now() + timeoutMs;
  const path = '/api/sessions/' + turn.session_id + '/research';
  while (Date.now() < deadline) {
    const session = await readJson(await page.request.get(path, { timeout: 3000 }));
    const motion = session.playback.find(item => item.run_id === job.id && item.mode === 'webots');
    const speech = session.playback.find(item => item.run_id === motion?.speech_run_id && item.mode === 'speech_webots');
    if (motion && speech) return { motion, speech };
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  throw new Error('Linked playback records were not saved.');
}
