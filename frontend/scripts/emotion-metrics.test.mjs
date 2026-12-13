import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { test } from 'node:test';
import { observationsCsv, summarize, validateProfile } from './emotion-metrics.mjs';

test('the frozen benchmark has 40 unique cases balanced across five expressions', async () => {
  const raw = await readFile(new URL('../../thesis/emotion_benchmark_v1.json', import.meta.url), 'utf8');
  const profile = validateProfile(JSON.parse(raw));
  assert.equal(profile.cases.length, 40);
  assert.throws(() => validateProfile({ ...profile, cases: profile.cases.slice(1) }), /balanced/);
  assert.throws(() => validateProfile({ ...profile, cases: [...profile.cases, profile.cases[0]] }), /unique/);
});

test('missing observations stay in both denominators and motion success stays independent of accuracy', () => {
  const rows = [
    {
      expected_emotion: 'relief', emotion: 'joy', expected_expression: 'joy', expression: 'joy',
      expected_gesture: 'JOY_01', gesture: 'JOY_01', completed_gesture: 'JOY_01',
      webots_outcome: 'completed', browser_speech_to_motion_ms: 0,
    },
    {
      expected_emotion: 'anger', emotion: 'anger', expected_expression: 'concern', expression: 'surprise',
      expected_gesture: 'CONCERN_01', gesture: 'SURPRISE_01', completed_gesture: 'SURPRISE_01',
      webots_outcome: 'completed', browser_speech_to_motion_ms: 120,
    },
    { expected_emotion: 'joy', expected_expression: 'joy', error: 'timed out', provider: 'deterministic_fallback' },
  ];
  const stats = summarize(rows);
  assert.equal(stats.user_emotion.accuracy, 1 / 3);
  assert.equal(stats.robot_expression.accuracy, 1 / 3);
  assert.equal(stats.robot_expression.macro_f1, 1 / 3);
  assert.equal(stats.robot_expression.confusion.joy.unavailable, 1);
  assert.equal(stats.robot_expression.confusion.concern.surprise, 1);
  assert.equal(stats.completed_clips, 2);
  assert.equal(stats.correct_expression_delivered, 1);
  assert.equal(stats.errors, 1);
  assert.equal(stats.model_fallbacks, 1);
  assert.deepEqual(stats.timing_ms.browser_speech_to_motion_ms, { n: 2, median: 60, p95: 120 });
  assert.deepEqual(stats.timing_ms.response_ms, { n: 0, median: null, p95: null });
});

test('CSV preserves commas, quotes, missing values and booleans', () => {
  const rows = [{ case_id: 'n01', error: 'missing "motion", timeout', clarification: false },
    { case_id: 'n02', error: null, clarification: true }];
  assert.equal(observationsCsv(rows),
    'case_id,error,clarification\n"n01","missing ""motion"", timeout","false"\n"n02","","true"\n');
});
