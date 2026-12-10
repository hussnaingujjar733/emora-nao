import { useEffect, useRef, useState } from 'react';
import { type WebotsPlayback } from './usePlayback';

import { fetchWebotsStatus, playWebots, type WebotsCue, type WebotsJob, type WebotsStatus } from './webots';

export function VirtualNao({ turn, speechEnabled, synced, onSpeak, onStop }: {
  turn?: WebotsCue;
  speechEnabled: boolean;
  synced: boolean;
  onSpeak: (motion: WebotsPlayback) => void;
  onStop: () => void;
}) {
  const [status, setStatus] = useState<WebotsStatus>();
  const [job, setJob] = useState<WebotsJob>();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);

  useEffect(() => {
    const abort = new AbortController();
    async function refresh() {
      try {
        const result = await fetchWebotsStatus(abort.signal);
        if (!abort.signal.aborted) setStatus(result);
      } catch {
        if (!abort.signal.aborted) setStatus(undefined);
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 2000);
    return () => { abort.abort(); active.current?.abort(); window.clearInterval(timer); };
  }, []);

  function motion(cue: WebotsCue): WebotsPlayback {
    return async (speechRun, report, stop) => {
      if (active.current) throw new Error('The simulator is already running a gesture.');
      const controller = new AbortController();
      active.current = controller;
      const signal = AbortSignal.any([controller.signal, stop, AbortSignal.timeout(20000)]);
      setRunning(true);
      setJob(undefined);
      setError('');
      try {
        let sawStart = false;
        await playWebots(cue, speechRun, signal, current => {
          setJob(current);
          if (current.state === 'started' && !sawStart) {
            sawStart = true;
            report('started');
          }
        });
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
