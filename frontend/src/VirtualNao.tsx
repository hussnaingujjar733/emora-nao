import { useEffect, useRef, useState } from 'react';
import { type WebotsPlayback } from './usePlayback';

type Turn = { session_id: string; interaction_id: string; gesture: { id: string } };
type Status = { enabled: boolean; connected: boolean; gesture_ids: string[] };
type Job = { id: string; state: 'queued' | 'claimed' | 'started' | 'completed' | 'error'; simulated_ms?: number };
const pending = (job: Job) => ['queued', 'claimed', 'started'].includes(job.state);

export function VirtualNao({ turn, speechEnabled, synced, onSpeak, onStop }: {
  turn?: Turn;
  speechEnabled: boolean;
  synced: boolean;
  onSpeak: (motion: WebotsPlayback) => void;
  onStop: () => void;
}) {
  const [status, setStatus] = useState<Status>();
  const [job, setJob] = useState<Job>();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);

  useEffect(() => {
    const abort = new AbortController();
    async function refresh() {
      try {
        const response = await fetch('/api/simulator/status', { signal: abort.signal });
        if (response.ok && !abort.signal.aborted) setStatus(await response.json());
      } catch {
        if (!abort.signal.aborted) setStatus(undefined);
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 2000);
    return () => { abort.abort(); active.current?.abort(); window.clearInterval(timer); };
  }, []);

  function motion(cue: Turn): WebotsPlayback {
    return async (speechRun, report, stop) => {
      if (active.current) throw new Error('The simulator is already running a gesture.');
      const controller = new AbortController();
      active.current = controller;
      const signal = AbortSignal.any([controller.signal, stop, AbortSignal.timeout(20000)]);
      setRunning(true);
      setJob(undefined);
      setError('');
      const base = '/api/simulator/sessions/' + cue.session_id;
      try {
        const response = await fetch(base + '/interactions/' + cue.interaction_id, {
          method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ speech_run_id: speechRun || null }),
        });
        const queued = await response.json();
        if (!response.ok) throw new Error(queued.detail ?? 'Could not start Webots gesture.');
        let current: Job = queued;
        setJob(current);
        let sawStart = false;
        while (pending(current)) {
          await new Promise(resolve => window.setTimeout(resolve, 200));
          const update = await fetch(base + '/jobs/' + current.id, { signal });
          if (!update.ok) throw new Error('Could not read the Webots job status.');
          current = await update.json();
          signal.throwIfAborted();
          setJob(current);
          if (current.state === 'started' && !sawStart) {
            sawStart = true;
            report('started');
          }
        }
        if (current.state !== 'completed') throw new Error('Webots did not complete the gesture.');
      } catch (failure) {
        if (stop.aborted) {
          setError('Audio stopped. A queued Webots clip may still finish and return to rest.');
          setJob(undefined);
        } else if (!controller.signal.aborted) {
          setError(failure instanceof Error ? failure.message : 'Could not play in Webots.');
        }
        throw failure;
      } finally {
        if (active.current === controller) {
          active.current = null;
          if (!controller.signal.aborted) setRunning(false);
        }
      }
    };
  }

  const supported = turn && status?.gesture_ids.includes(turn.gesture.id);
  const ready = Boolean(supported && status?.connected);
  return <section className="simulator-strip" aria-label="Webots NAO">
    <div><strong>Webots NAO</strong>
      <p>{status?.connected ? 'Virtual controller connected'
        : status?.enabled ? 'Waiting for virtual controller' : 'Simulator bridge offline'}</p>
    </div>
    <button className="secondary" type="button" disabled={!synced && (!ready || !speechEnabled || running)}
      onClick={() => { if (synced) onStop(); else if (turn) onSpeak(motion(turn)); }}>
      {synced ? 'Stop combined playback' : 'Speak and move in Webots'}
    </button>
    <button className="secondary" type="button" disabled={!ready || running || synced}
      onClick={() => { if (turn) void motion(turn)(null, () => {}, new AbortController().signal).catch(() => {}); }}>
      Play in Webots
    </button>
    {status?.connected && turn && !supported && <p>No Webots clip for this gesture.</p>}
    <span role="status" aria-label="Webots playback">{error ||
      (job ? job.state + (job.simulated_ms ? ' · ' + job.simulated_ms + ' ms simulated' : '') : '')}</span>
  </section>;
}
