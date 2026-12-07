import { useEffect, useState } from 'react';

type Turn = { session_id: string; interaction_id: string; gesture: { id: string } };
type Status = { enabled: boolean; connected: boolean; gesture_ids: string[] };
type Job = { id: string; state: 'queued' | 'claimed' | 'started' | 'completed' | 'error'; simulated_ms?: number };
const pending = (job: Job) => ['queued', 'claimed', 'started'].includes(job.state);

export function VirtualNao({ turn }: { turn?: Turn }) {
  const [status, setStatus] = useState<Status>();
  const [run, setRun] = useState<{ sessionId: string; job: Job }>();
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const runId = run?.job.id;
  const sessionId = run?.sessionId;
  const running = Boolean(run && pending(run.job));

  useEffect(() => {
    const abort = new AbortController();
    async function refresh() {
      try {
        const response = await fetch('/api/simulator/status', { signal: abort.signal });
        if (response.ok) setStatus(await response.json());
      } catch {
        if (!abort.signal.aborted) setStatus(undefined);
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 2000);
    return () => { abort.abort(); window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    if (!running || !runId || !sessionId) return;
    const abort = new AbortController();
    const timer = window.setInterval(async () => {
      try {
        const response = await fetch('/api/simulator/sessions/' + sessionId + '/jobs/' + runId,
          { signal: abort.signal });
        if (!response.ok) throw new Error();
        const job: Job = await response.json();
        if (!abort.signal.aborted) setRun({ sessionId, job });
      } catch {
        if (abort.signal.aborted) return;
        setError('Could not read the Webots job status.');
        setRun(undefined);
      }
    }, 350);
    return () => { abort.abort(); window.clearInterval(timer); };
  }, [running, runId, sessionId]);

  async function play() {
    if (!turn || submitting || running) return;
    setSubmitting(true);
    setError('');
    try {
      const response = await fetch('/api/simulator/sessions/' + turn.session_id + '/interactions/' + turn.interaction_id,
        { method: 'POST', signal: AbortSignal.timeout(6000) });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail ?? 'Could not start Webots gesture.');
      setRun({ sessionId: turn.session_id, job: result });
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Could not start Webots gesture.');
    } finally {
      setSubmitting(false);
    }
  }

  const supported = turn && status?.gesture_ids.includes(turn.gesture.id);
  return <section className="simulator-strip" aria-label="Webots NAO">
    <div><strong>Webots NAO</strong>
      <p>{status?.connected ? 'Virtual controller connected'
        : status?.enabled ? 'Waiting for virtual controller' : 'Simulator bridge offline'}</p>
    </div>
    <button className="secondary" type="button" onClick={() => void play()}
      disabled={!supported || !status?.connected || running || submitting}>Play in Webots</button>
    {status?.connected && turn && !supported && <p>No Webots clip for this gesture.</p>}
    <span role="status" aria-label="Webots playback">{error ||
      (run ? run.job.state + (run.job.simulated_ms ? ' · ' + run.job.simulated_ms + ' ms simulated' : '') : '')}</span>
  </section>;
}
