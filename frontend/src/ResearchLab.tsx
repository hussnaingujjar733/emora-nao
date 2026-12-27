import { useEffect, useRef, useState } from 'react';

const conditions = ['A', 'B', 'C'] as const;
export type Condition = typeof conditions[number];
export type Scenario = { id: string; title: string; turns: string[] };
export type Pilot = { scenario: Scenario; condition: Condition; mode: 'demo' | 'study' };
export type History = Record<string, Partial<Record<Condition, string[]>>>;

const names = { A: 'Scripted', B: 'Neutral', C: 'Adaptive' };
const storageKey = 'emora.demo.sessions.v2';

export function loadHistory(): History {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey) ?? '{}');
    return saved && typeof saved === 'object' && !Array.isArray(saved) ? saved : {};
  } catch {
    return {};
  }
}

export function saveHistory(history: History) {
  try {
    localStorage.setItem(storageKey, JSON.stringify(history));
  } catch {
    // The current tab still has its run IDs when storage is disabled.
  }
}

export function rememberRun(history: History, scenario: string, condition: Condition, session: string): History {
  const runs = history[scenario];
  const earlier = runs?.[condition] ?? [];
  return { ...history, [scenario]: {
    ...runs, [condition]: [session, ...earlier.filter(id => id !== session)].slice(0, 25),
  } };
}

type Run = {
  session_id: string;
  summary: {
    turns: number; mean_backend_response_ms: number; mean_end_to_end_ms: number | null;
    repairs: number; clarifications: number; playback_runs: number;
  };
  interactions: Array<{
    interaction_id: string;
    provider: string;
    robot_expression: string;
    gesture: { id: string };
    interpretation: { emotion: string; uncertain: boolean; correction: boolean };
  }>;
  playback: Array<{
    run_id: string; interaction_id: string; mode: string; outcome: string;
    elapsed_ms: number; speech_start_ms: number | null; gesture_start_ms: number | null;
    speech_end_ms?: number | null; queue_to_start_ms?: number | null;
  }>;
};

function comparisonUrl(a: string, b: string, c: string) {
  return '/api/research/comparison?' + new URLSearchParams({ a, b, c });
}

export function ResearchLab({ pilot, step, history, busy, onStart, onPrompt, onRun,
  allowDemo, sessionMode, demoBannerVisible }: {
  allowDemo: boolean;
  sessionMode: Pilot['mode'];
  demoBannerVisible: boolean;
  pilot: Pilot | null;
  step: number;
  history: History;
  busy: boolean;
  onStart: (pilot: Pilot) => void;
  onPrompt: (text: string) => void;
  onRun: (scenario: string, condition: Condition, session: string) => void;
}) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [selected, setSelected] = useState('');
  const [error, setError] = useState('');
  const [report, setReport] = useState<{ path: string; mode: Pilot['mode']; runs: Record<Condition, Run> } | null>(null);
  const [selection, setSelection] = useState<Partial<Record<Condition, string>>>({});
  const [loading, setLoading] = useState(false);
  const [reference, setReference] = useState('');
  const [referenceResult, setReferenceResult] = useState('');
  const runner = useRef<AbortController | null>(null);
  const scenario = scenarios.find(item => item.id === selected);
  const sessions = history[selected];
  function sessionFor(condition: Condition) {
    const ids = sessions?.[condition];
    const current = selection[condition];
    return current && ids?.includes(current) ? current : ids?.[0];
  }
  const a = sessionFor('A');
  const b = sessionFor('B');
  const c = sessionFor('C');
  const comparisonPath = a && b && c ? comparisonUrl(a, b, c) : '';

  useEffect(() => {
    const request = new AbortController();
    fetch('/api/research/scenarios', { signal: request.signal })
      .then(response => {
        if (!response.ok) throw new Error();
        return response.json() as Promise<Scenario[]>;
      })
      .then(items => { setScenarios(items); setSelected(items[0]?.id ?? ''); })
      .catch(() => { if (!request.signal.aborted) setError('Could not load scenarios.'); });
    return () => request.abort();
  }, []);
  useEffect(() => () => runner.current?.abort(), []);

  async function loadComparison(path: string, signal: AbortSignal) {
    const response = await fetch(path, { signal });
    if (!response.ok) throw new Error('The comparison could not be loaded.');
    const { mode, runs } = await response.json() as { mode: Pilot['mode']; runs: Record<Condition, Run> };
    signal.throwIfAborted();
    setReport({ path, mode, runs });
  }

  async function compare() {
    setLoading(true);
    setError('');
    try {
      await loadComparison(comparisonPath, AbortSignal.timeout(10000));
    } catch {
      setError('The comparison could not be loaded. Check that all three runs are available.');
    } finally {
      setLoading(false);
    }
  }

  async function runReference(current: Scenario) {
    if (runner.current || !allowDemo) return;
    const controller = new AbortController();
    runner.current = controller;
    const completed: Record<Condition, string> = { A: '', B: '', C: '' };
    setReferenceResult('');
    setError('');
    try {
      for (const condition of conditions) {
        let sessionId: string | undefined;
        for (const [index, text] of current.turns.entries()) {
          setReference(`Condition ${condition} · Prompt ${index + 1} of ${current.turns.length}`);
          const response = await fetch('/api/interactions', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text, condition, mode: 'demo', scenario_id: current.id, session_id: sessionId }),
            signal: AbortSignal.any([controller.signal, AbortSignal.timeout(12000)]),
          });
          if (!response.ok) throw new Error('The scenario turn failed.');
          const turn: { session_id: string } = await response.json();
          controller.signal.throwIfAborted();
          sessionId = turn.session_id;
        }
        if (!sessionId) throw new Error('The scenario has no prompts.');
        completed[condition] = sessionId;
        onRun(current.id, condition, sessionId);
      }
      setReference('Loading the comparison…');
      setSelection(completed);
      await loadComparison(comparisonUrl(completed.A, completed.B, completed.C),
        AbortSignal.any([controller.signal, AbortSignal.timeout(10000)]));
      setReferenceResult('Reference comparison complete');
    } catch {
      if (controller.signal.aborted) setReferenceResult('Reference comparison stopped');
      else setError('The reference comparison stopped. Completed runs are available in the history.');
    } finally {
      runner.current = null;
      setReference('');
    }
  }

  return <section className="panel research-lab" id="experiments" aria-labelledby="experiments-title">
    <div className="panel-header">
      <div><h2 id="experiments-title">Experiment Studio</h2><p>Versioned scenarios and condition comparisons</p></div>
      <select aria-label="Scenario" value={selected} disabled={!scenarios.length || busy || loading || Boolean(reference)}
        onChange={event => { setSelected(event.target.value); setSelection({}); setError(''); setReferenceResult(''); }}>
        {scenarios.map(item => <option value={item.id} key={item.id}>{item.title}</option>)}
      </select>
    </div>
    {!demoBannerVisible && (reference || (report?.path === comparisonPath && report.mode === 'demo')) &&
      <p className="demo-banner" role="note">DEMO MODE — NOT FOR PARTICIPANT DATA</p>}
    <div className="reference-action">
      <div><strong>Reference comparison</strong><p>Use the same prompts across A, B and C to measure response time, clarification and repair. Demo runs require server opt-in and submit text with deterministic responses.</p></div>
      <div className="reference-buttons">
        {reference ? <button className="secondary" type="button" onClick={() => runner.current?.abort()}>Stop reference run</button>
          : <button className="send" type="button" disabled={!allowDemo || !scenario || busy || loading} onClick={() => { if (scenario) void runReference(scenario); }}>Run all conditions</button>}
        {(reference || referenceResult) && <span role="status">{reference || referenceResult}</span>}
      </div>
    </div>
    <div className="pilot-options">
      {conditions.map(condition => <button key={condition} className="pilot-option"
        disabled={!scenario || busy} onClick={() => { if (scenario) onStart({ scenario, condition, mode: sessionMode }); }}>
        <strong>{condition} · {names[condition]}</strong><span>{sessions?.[condition] ? 'Run again' : 'Start run'}</span>
      </button>)}
    </div>
    {pilot && <div className="pilot-progress">
      <div><strong>{pilot.scenario.title} · Condition {pilot.condition} · {pilot.mode === 'demo' ? 'Demo' : 'Study'}</strong>
        <p>{step >= pilot.scenario.turns.length ? 'Run complete' : 'Prompt ' + (step + 1) + ' of ' + pilot.scenario.turns.length}</p>
      </div>
      {step < pilot.scenario.turns.length && <button className="secondary" disabled={busy}
        onClick={() => onPrompt(pilot.scenario.turns[step])}>Load next prompt</button>}
    </div>}
    {sessions && <div className="comparison-actions" aria-label="Completed run history">
      {conditions.map(condition => {
        const ids = sessions[condition];
        return ids?.length ? <label key={condition}>Condition {condition}{' '}
          <select aria-label={'Saved condition ' + condition + ' run'} value={sessionFor(condition)}
            onChange={event => setSelection(previous => ({ ...previous, [condition]: event.target.value }))}>
            {ids.map(id => <option key={id} value={id}>{id.slice(0, 8)}</option>)}
          </select>
        </label> : null;
      })}
    </div>}
    <div className="comparison-actions">
      <button className="secondary" disabled={!comparisonPath || loading || Boolean(reference)} onClick={() => void compare()}>
        {loading ? 'Loading…' : 'Compare A / B / C'}
      </button>
      {comparisonPath ? <><a href={comparisonPath + '&format=csv'}>Comparison CSV</a>
        <a href={comparisonPath}>Comparison JSON</a></>
        : <p>Complete one run in each condition to compare.</p>}
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    {report && report.path === comparisonPath && <div className="run-grid" aria-label="Condition comparison">
      {conditions.map(condition => {
        const run = report.runs[condition];
        return <article className="run-card" key={condition}>
          <h3>{condition} · {names[condition]}</h3>
          <dl><div><dt>Mean backend response</dt><dd>{run.summary.mean_backend_response_ms} ms</dd></div>
            <div><dt>Mean turn to first playback completion</dt><dd>{run.summary.mean_end_to_end_ms === null ? '—' :
              run.summary.mean_end_to_end_ms + ' ms'}</dd></div>
            <div><dt>Turns with completed playback</dt><dd>{run.summary.playback_runs}</dd></div>
            <div><dt>Clarifications</dt><dd>{run.summary.clarifications}</dd></div>
            <div><dt>Repairs</dt><dd>{run.summary.repairs}</dd></div></dl>
          <ol>{run.interactions.map(turn => <li key={turn.interaction_id}>
            <strong>{turn.gesture.id}</strong> · {turn.provider.replaceAll('_', ' ')}
            <p>{turn.interpretation.emotion} → {turn.robot_expression}
              {turn.interpretation.correction && ' · correction'}
              {turn.interpretation.uncertain && ' · clarification'}</p>
            {run.playback.filter(event => event.interaction_id === turn.interaction_id).map(event =>
              <p key={event.run_id}>{event.mode === 'speech_webots' ? 'speech + Webots' : event.mode} {event.outcome} · {event.elapsed_ms} ms{event.mode === 'webots' && ' simulated'}
                {event.speech_start_ms !== null && ' · speech at ' + event.speech_start_ms + ' ms'}
                {event.speech_end_ms != null && ' · speech ended at ' + event.speech_end_ms + ' ms'}
                {event.mode !== 'webots' && event.gesture_start_ms !== null && ' · gesture at ' + event.gesture_start_ms + ' ms'}
                {event.queue_to_start_ms != null && ' · queue to controller start ' + event.queue_to_start_ms + ' ms'}</p>)}
          </li>)}</ol>
          <a href={'/api/sessions/' + run.session_id + '/research'}>Session JSON</a>
        </article>;
      })}
    </div>}
  </section>;
}
