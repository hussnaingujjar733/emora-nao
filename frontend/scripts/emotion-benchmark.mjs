import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';
import { gestures, observationsCsv, summarize, validateProfile } from './emotion-metrics.mjs';
import { instrumentSpeech, linkedPlayback, playCombined, readJson } from './research-playback.mjs';

const { values } = parseArgs({ options: {
  url: { type: 'string', default: 'http://127.0.0.1:7860' },
  output: { type: 'string' },
  limit: { type: 'string' },
} });
const url = new URL(values.url);
assert.ok(url.protocol === 'http:' && ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname)
  && url.pathname === '/' && !url.search && !url.hash && !url.username && !url.password,
'Use a local Studio origin, such as http://127.0.0.1:7860.');
const source = await readFile(new URL('../../thesis/emotion_benchmark_v1.json', import.meta.url), 'utf8');
const profile = validateProfile(JSON.parse(source));
const limit = values.limit === undefined ? profile.cases.length : Number(values.limit);
assert.ok(Number.isInteger(limit) && limit >= 1 && limit <= profile.cases.length, 'Invalid case limit.');
const cases = profile.cases.slice(0, limit);
const output = resolve(values.output ?? join('pilot-results', 'emotion-' + new Date().toISOString().replaceAll(':', '-')));

function emptyObservation(test) {
  return {
    case_id: test.id, expected_emotion: test.emotion, expected_expression: test.expression,
    expected_gesture: gestures[test.expression], expected_clarification: test.clarification ?? false,
    expected_repair: test.repair ?? false, emotion: null, expression: null, gesture: null,
    clarification: null, repair: null, provider: null, model: null, model_failed: null,
    session_id: null, interaction_id: null, speech_run_id: null, webots_job_id: null,
    speech_outcome: null, webots_outcome: null, motion_profile: null, completed_gesture: null, response_ms: null,
    browser_speech_to_motion_ms: null, webots_queue_to_start_ms: null, webots_duration_simulated_ms: null,
    error: null,
  };
}

async function submit(page, text) {
  await page.getByRole('textbox', { name: 'Your message' }).fill(text);
  const [response] = await Promise.all([
    page.waitForResponse(item => new URL(item.url()).pathname === '/api/interactions'
      && item.request().method() === 'POST', { timeout: 24000 }),
    page.getByRole('button', { name: 'Send', exact: true }).click(),
  ]);
  const turn = await readJson(response);
  assert.equal(turn.condition, 'C');
  assert.equal(turn.model, profile.model, 'Unexpected model identifier.');
  assert.ok(['local_model', 'local_model_policy_override', 'deterministic_fallback'].includes(turn.provider),
    'Unexpected dialogue provider.');
  assert.ok(turn.metrics.usage?.estimated_cost_usd === 0
    || turn.provider === 'deterministic_fallback' && !turn.metrics.usage, 'Unexpected model charge.');
  return turn;
}

async function observe(browser, test, motionProfile) {
  const row = emptyObservation(test);
  let page;
  try {
    page = await browser.newPage({ baseURL: url.href });
    page.setDefaultTimeout(6000);
    await page.addInitScript(instrumentSpeech);
    await page.goto('/', { timeout: 10000 });
    // Suppress automatic text-only Webots playback while the prompt and context are sent.
    await page.getByRole('button', { name: 'Show browser avatar' }).click();
    for (const text of test.context ?? []) await submit(page, text);
    const turn = await submit(page, test.text);
    Object.assign(row, {
      emotion: turn.interpretation.emotion, expression: turn.robot_expression, gesture: turn.gesture.id,
      clarification: turn.metrics.clarification, repair: turn.metrics.repair,
      provider: turn.provider, model: turn.model, model_failed: turn.metrics.model_failed,
      session_id: turn.session_id, interaction_id: turn.interaction_id, response_ms: turn.metrics.response_ms,
    });
    await page.getByRole('button', { name: 'Show live Webots' }).click();
    const job = await playCombined(page, turn);
    row.webots_job_id = job.id;
    let records;
    try {
      records = await linkedPlayback(page, turn, job, 20000);
    } finally {
      const path = `/api/simulator/sessions/${turn.session_id}/jobs/${job.id}`;
      const result = await readJson(await page.request.get(path, { timeout: 3000 }));
      row.webots_outcome = result.state;
      row.motion_profile = result.motion_profile ?? "baseline-v1";
      if (result.state === 'completed') {
        row.completed_gesture = result.gesture_id;
        row.webots_duration_simulated_ms = result.simulated_ms;
      }
    }
    const { speech, motion } = records;
    Object.assign(row, {
      speech_run_id: speech.run_id, speech_outcome: speech.outcome,
      browser_speech_to_motion_ms: speech.gesture_start_ms != null && speech.speech_start_ms != null
        ? speech.gesture_start_ms - speech.speech_start_ms : null,
      webots_queue_to_start_ms: motion.queue_to_start_ms,
    });
    assert.equal(row.webots_outcome, motion.outcome, 'Controller status and export disagree.');
    assert.equal(row.motion_profile, motionProfile, 'The controller motion profile changed during the benchmark.');
    assert.equal(speech.outcome, 'completed', 'Combined browser playback did not complete.');
    assert.equal(row.webots_outcome, 'completed', 'Webots motion did not complete.');
    assert.equal(row.completed_gesture, turn.gesture.id, 'Webots reported an unexpected gesture.');
    assert.ok(Number.isFinite(row.browser_speech_to_motion_ms) && row.browser_speech_to_motion_ms >= 0,
      'Browser motion timing unavailable.');
  } catch (error) {
    row.error = error.message.split('\n')[0];
  } finally {
    await page?.close().catch(() => {});
  }
  return row;
}

const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM_PATH,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-gpu-shader-disk-cache'],
});
try {
  const check = await browser.newPage({ baseURL: url.href });
  const health = await readJson(await check.request.get('/api/health', { timeout: 4000 }));
  assert.equal(health.provider, 'local_model', 'Start the local Qwen3 Studio profile first.');
  await readJson(await check.request.get('/api/simulator/ready', { timeout: 4000 }));
  const simulator = await readJson(await check.request.get('/api/simulator/status', { timeout: 4000 }));
  assert.ok(Object.values(gestures).every(id => simulator.gesture_ids.includes(id)),
    'This Webots instance lacks the approved benchmark clips. Rebuild the live Studio.');
  await check.close();
  await mkdir(dirname(output), { recursive: true });
  await mkdir(output);
  const observations = [];
  const motionProfile = simulator.motion_profile ?? 'baseline-v1';
  for (const test of cases) {
    const row = await observe(browser, test, motionProfile);
    observations.push(row);
    console.log(`[${observations.length}/${cases.length}] ${row.case_id} ${row.expression ?? 'unavailable'} ${row.completed_gesture ?? row.error ?? 'incomplete'}`);
  }
  const summary = summarize(observations);
  const report = {
    captured_at: new Date().toISOString(), profile_id: profile.profile_id,
    profile_sha256: createHash('sha256').update(source).digest('hex'),
    model: profile.model, condition: 'C', motion_profile: motionProfile, browser_version: browser.version(),
    speech: 'instrumented_browser_events', available_cases: profile.cases.length, summary, observations,
  };
  await writeFile(join(output, 'emotion-benchmark.json'), JSON.stringify(report, null, 2) + '\n', { flag: 'wx' });
  await writeFile(join(output, 'emotion-benchmark.csv'), observationsCsv(observations), { flag: 'wx' });
  console.log(`Correct expressions delivered: ${summary.correct_expression_delivered}/${summary.attempts}. Reports saved to ${output}`);
  if (summary.errors) process.exitCode = 1;
} finally {
  await browser.close();
}
