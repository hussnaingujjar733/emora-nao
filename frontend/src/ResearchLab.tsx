import { useEffect, useState } from 'react';

const conditions = ['A', 'B', 'C'] as const;
export type Condition = typeof conditions[number];
export type Scenario = { id: string; title: string; turns: string[] };
export type Pilot = { scenario: Scenario; condition: Condition };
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

type Run = {
  session_id: string;
  summary: { turns: number; mean_response_ms: number; repairs: number; clarifications: number; playback_runs: number };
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

export function ResearchLab({ pilot, step, history, busy, onStart, onPrompt }: {
  pilot: Pilot | null;
  step: number;
  history: History;
  busy: boolean;
  onStart: (pilot: Pilot) => void;
  onPrompt: (text: string) => void;
}) {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [selected, setSelected] = useState('');
  const [error, setError] = useState('');
  const [report, setReport] = useState<{ path: string; runs: Record<Condition, Run> } | null>(null);
  const [selection, setSelection] = useState<Partial<Record<Condition, string>>>({});
  const [loading, setLoading] = useState(false);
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
  const comparisonPath = a && b && c ? '/api/research/comparison?' + new URLSearchParams({ a, b, c }) : '';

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

  async function compare() {
    setLoading(true);
    setError('');
    try {
      const response = await fetch(comparisonPath, { signal: AbortSignal.timeout(10000) });
      if (!response.ok) throw new Error();
      const data = await response.json() as { runs: Record<Condition, Run> };
      setReport({ path: comparisonPath, runs: data.runs });
    } catch {
      setError('The comparison could not be loaded. Check that all three runs are available.');
    } finally {
      setLoading(false);
    }
  }

  return <section className="panel research-lab" id="experiments" aria-labelledby="experiments-title">
    <div className="panel-header">
      <div><h2 id="experiments-title">Experiment Studio</h2><p>Demo runs · Research rehearsal</p></div>
      <select aria-label="Scenario" value={selected} disabled={!scenarios.length || busy || loading}
        onChange={event => { setSelected(event.target.value); setSelection({}); setError(''); }}>
        {scenarios.map(item => <option value={item.id} key={item.id}>{item.title}</option>)}
      </select>
    </div>
    <div className="pilot-options">
      {conditions.map(condition => <button key={condition} className="pilot-option"
        disabled={!scenario || busy} onClick={() => { if (scenario) onStart({ scenario, condition }); }}>
        <strong>{condition} · {names[condition]}</strong><span>{sessions?.[condition] ? 'Run again' : 'Start run'}</span>
      </button>)}
    </div>
    {pilot && <div className="pilot-progress">
      <div><strong>{pilot.scenario.title} · Condition {pilot.condition}</strong>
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
      <button className="secondary" disabled={!comparisonPath || loading} onClick={() => void compare()}>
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
          <dl><div><dt>Mean response</dt><dd>{run.summary.mean_response_ms} ms</dd></div>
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
