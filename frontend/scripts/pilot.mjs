import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';

const { values } = parseArgs({ options: {
  url: { type: 'string', default: 'http://127.0.0.1:3000' },
  output: { type: 'string' },
} });
const url = new URL(values.url);
if (!['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname)) {
  throw new Error('The pilot uses a local demo Studio.');
}
const source = await readFile(new URL('../../thesis/pilot_profile.json', import.meta.url), 'utf8');
const profile = JSON.parse(source);
const neutral = { gesture: 'NEUTRAL_01', clarification: false, repair: false };
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH, args: ['--use-angle=swiftshader'] });
const observations = [];

async function data(response) {
  if (!response.ok()) throw new Error(await response.text());
  return response.json();
}

async function linkedPlayback(page, turn, job) {
  for (let attempt = 0; attempt < 30; attempt++) {
    const session = await data(await page.request.get('/api/sessions/' + turn.session_id + '/research'));
    const motion = session.playback.find(item => item.run_id === job.id && item.mode === 'webots');
    const speech = session.playback.find(item => item.run_id === motion?.speech_run_id && item.mode === 'speech_webots');
    if (motion && speech) return { motion, speech };
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  throw new Error('Linked playback records were not saved.');
}

async function runCondition(page, lab, scenario, condition, order) {
  const name = condition === 'B' ? 'B · Neutral' : 'C · Adaptive';
  const simulator = page.getByRole('region', { name: 'Webots NAO' });
  await lab.getByRole('button', { name }).click();
  for (const [step, adaptive] of scenario.expected_adaptive.entries()) {
    if (step) await lab.getByRole('button', { name: 'Load next prompt' }).click();
    const response = page.waitForResponse(item =>
      new URL(item.url()).pathname === '/api/interactions' && item.request().method() === 'POST');
    await page.getByRole('button', { name: 'Send' }).click();
    const turn = await data(await response);
    const expected = condition === 'B' ? neutral : adaptive;
    assert.equal(turn.provider, profile.provider);
    assert.equal(turn.condition, condition);
    assert.equal(turn.scenario_id, scenario.id);
    assert.equal(turn.scenario_step, step);
    assert.equal(turn.gesture.id, expected.gesture);
    assert.equal(turn.metrics.clarification, expected.clarification);
    assert.equal(turn.metrics.repair, expected.repair);

    const queue = page.waitForResponse(item => item.request().method() === 'POST'
      && new URL(item.url()).pathname.startsWith('/api/simulator/sessions/'));
    await simulator.getByRole('button', { name: 'Speak and move in Webots' }).click();
    const job = await data(await queue);
    const { speech, motion } = await linkedPlayback(page, turn, job);
    assert.equal(speech.outcome, 'completed');
    assert.equal(motion.outcome, 'completed');
    assert.ok(speech.speech_end_ms >= speech.speech_start_ms && speech.speech_start_ms != null);
    assert.ok(motion.queue_to_start_ms >= 0 && motion.queue_to_start_ms != null);
    observations.push({
      scenario: scenario.id, order, condition, turn: step + 1, gesture: turn.gesture.id,
      clarification: turn.metrics.clarification, repair: turn.metrics.repair,
      response_ms: turn.metrics.response_ms, browser_speech_start_ms: speech.speech_start_ms,
      webots_queue_to_start_ms: motion.queue_to_start_ms, webots_duration_simulated_ms: motion.elapsed_ms,
    });
    console.log(scenario.id, order, condition, step + 1, turn.gesture.id);
  }
  await lab.getByText('Run complete').waitFor();
}

function median(values) {
  const sorted = values.slice().sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
}

try {
  const page = await browser.newPage({ baseURL: url.href });
  await page.addInitScript(() => {
    speechSynthesis.speak = utterance => {
      setTimeout(() => utterance.dispatchEvent(new Event('start')), 30);
      setTimeout(() => utterance.dispatchEvent(new Event('end')), 1000);
    };
  });
  const health = await data(await page.request.get('/api/health'));
  assert.equal(health.provider, profile.provider, 'The pilot requires deterministic demo mode.');
  const scenarios = await data(await page.request.get('/api/research/scenarios'));
  for (const scenario of profile.scenarios) {
    const registered = scenarios.find(item => item.id === scenario.id);
    assert.deepEqual(registered?.turns, scenario.prompts, 'Scenario wording must match the pilot profile.');
    assert.equal(scenario.prompts.length, scenario.expected_adaptive.length);
  }
  await page.goto('/');
  await page.getByText('Virtual controller connected').waitFor({ timeout: 30000 });
  const lab = page.getByRole('region', { name: 'Experiment Studio' });
  for (const scenario of profile.scenarios) {
    await lab.getByRole('combobox', { name: 'Scenario' }).selectOption(scenario.id);
    for (const order of profile.trial_orders) {
      for (const condition of order) await runCondition(page, lab, scenario, condition, order.join(''));
    }
  }

  const summary = Object.fromEntries(['B', 'C'].map(condition => {
    const rows = observations.filter(item => item.condition === condition);
    return [condition, {
      turns: rows.length, clarifications: rows.filter(item => item.clarification).length,
      repairs: rows.filter(item => item.repair).length,
      median_response_ms: +median(rows.map(item => item.response_ms)).toFixed(2),
      median_webots_queue_to_start_ms: median(rows.map(item => item.webots_queue_to_start_ms)),
    }];
  }));
  const report = {
    captured_at: new Date().toISOString(), profile, profile_sha256: createHash('sha256').update(source).digest('hex'),
    browser_version: browser.version(), summary, observations,
  };
  const rows = Object.entries(summary).map(([id, s]) =>
    '| ' + [id, s.turns, s.clarifications, s.repairs, s.median_response_ms, s.median_webots_queue_to_start_ms].join(' | ') + ' |');
  const markdown = ['# Simulated NAO B/C software pilot', '', 'Profile: ' + profile.profile_id,
    '', 'Processed ' + observations.length + ' turns using simulated gestures and instrumented browser speech events.',
    'These measurements come from a deterministic software rehearsal. No participant ratings were collected.', '',
    '| Condition | Turns | Clarifications | Repairs | Median backend response (ms) | Median Webots queue to start (ms) |',
    '| --- | ---: | ---: | ---: | ---: | ---: |', ...rows, ''].join('\n');
  const output = values.output ?? join('pilot-results', report.captured_at.replaceAll(':', '-'));
  await mkdir(output, { recursive: true });
  await writeFile(join(output, 'bc-pilot.json'), JSON.stringify(report, null, 2) + '\n', { flag: 'wx' });
  await writeFile(join(output, 'bc-pilot.md'), markdown, { flag: 'wx' });
  console.log('Pilot reports saved in', output);
} finally {
  await browser.close();
}
