import assert from 'node:assert/strict';

export const gestures = Object.freeze({
  neutral: 'NEUTRAL_01', joy: 'JOY_01', concern: 'CONCERN_01',
  surprise: 'SURPRISE_01', excitement: 'EXCITEMENT_01',
});
const expressions = Object.keys(gestures);
const emotions = [...expressions, 'sadness', 'anger', 'frustration', 'fear', 'relief'];
const timingFields = [
  'response_ms', 'browser_speech_to_motion_ms', 'webots_queue_to_start_ms', 'webots_duration_simulated_ms',
];

export function validateProfile(profile) {
  assert.match(profile.profile_id, /^[a-z0-9-]+$/);
  assert.match(profile.model, /^[A-Za-z0-9][A-Za-z0-9._:-]{0,99}$/);
  assert.ok(Array.isArray(profile.cases) && profile.cases.length > 0, 'The benchmark needs labelled cases.');
  const ids = new Set();
  const validText = text => typeof text === 'string' && text.trim().length > 0 && text.length <= 2000;
  const counts = Object.fromEntries(expressions.map(label => [label, 0]));
  for (const test of profile.cases) {
    assert.match(test.id, /^[a-z0-9-]+$/);
    assert.ok(!ids.has(test.id), 'Case IDs must be unique.');
    ids.add(test.id);
    assert.ok(validText(test.text), 'Each case needs a valid prompt.');
    assert.ok(emotions.includes(test.emotion), 'Unknown expected user emotion.');
    assert.ok(Object.hasOwn(gestures, test.expression), 'Unknown expected robot expression.');
    assert.ok(test.context === undefined
      || Array.isArray(test.context) && test.context.length <= 4 && test.context.every(validText),
    'Invalid conversation context.');
    assert.ok(test.clarification === undefined || typeof test.clarification === 'boolean');
    assert.ok(test.repair === undefined || typeof test.repair === 'boolean');
    counts[test.expression]++;
  }
  assert.equal(new Set(Object.values(counts)).size, 1, 'Target expressions must be balanced.');
  return profile;
}

function classify(rows, labels, expected, actual) {
  const columns = [...labels, 'unavailable'];
  const confusion = Object.fromEntries(labels.map(label => [
    label, Object.fromEntries(columns.map(column => [column, 0])),
  ]));
  for (const row of rows) {
    const prediction = labels.includes(row[actual]) ? row[actual] : 'unavailable';
    confusion[row[expected]][prediction]++;
  }
  const by_label = Object.fromEntries(labels.map(label => {
    const support = Object.values(confusion[label]).reduce((sum, count) => sum + count, 0);
    const predicted = labels.reduce((sum, other) => sum + confusion[other][label], 0);
    const matches = confusion[label][label];
    return [label, { support, predicted, matches, f1: support + predicted ? 2 * matches / (support + predicted) : null }];
  }));
  const withExamples = Object.values(by_label).filter(item => item.support);
  const hits = withExamples.reduce((sum, item) => sum + item.matches, 0);
  return {
    hits, total: rows.length, accuracy: hits / rows.length,
    macro_f1: withExamples.reduce((sum, item) => sum + item.f1, 0) / withExamples.length,
    by_label, confusion,
  };
}

function timing(rows, key) {
  const values = rows.map(row => row[key]).filter(Number.isFinite).sort((a, b) => a - b);
  const n = values.length;
  const middle = Math.floor(n / 2);
  return {
    n,
    median: n === 0 ? null : n % 2 ? values[middle] : (values[middle - 1] + values[middle]) / 2,
    p95: n === 0 ? null : values[Math.ceil(n * 0.95) - 1],
  };
}

export function summarize(rows) {
  return {
    attempts: rows.length,
    errors: rows.filter(row => row.error).length,
    model_fallbacks: rows.filter(row => row.provider === 'deterministic_fallback').length,
    user_emotion: classify(rows, emotions, 'expected_emotion', 'emotion'),
    robot_expression: classify(rows, expressions, 'expected_expression', 'expression'),
    completed_clips: rows.filter(row => row.webots_outcome === 'completed').length,
    correct_expression_delivered: rows.filter(row =>
      row.expression === row.expected_expression && row.gesture === row.expected_gesture
      && row.webots_outcome === 'completed' && row.completed_gesture === row.expected_gesture).length,
    clarification_matches: rows.filter(row => row.clarification === row.expected_clarification).length,
    repair_matches: rows.filter(row => row.repair === row.expected_repair).length,
    timing_ms: Object.fromEntries(timingFields.map(key => [key, timing(rows, key)])),
  };
}

export function observationsCsv(rows) {
  const fields = Object.keys(rows[0]);
  const cell = value => '"' + String(value ?? '').replaceAll('"', '""') + '"';
  return [fields.join(','), ...rows.map(row => fields.map(field => cell(row[field])).join(','))].join('\n') + '\n';
}
