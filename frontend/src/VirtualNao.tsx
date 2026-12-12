import { useEffect, useRef, useState } from 'react';
import { type WebotsPlayback } from './usePlayback';

import { playWebots, type WebotsCue, type WebotsJob, type WebotsStatus } from './webots';

export function useWebotsMotion() {
  const [job, setJob] = useState<WebotsJob>();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);

  useEffect(() => () => active.current?.abort(), []);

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

  function play(cue: WebotsCue) {
    void motion(cue)(null, () => {}, new AbortController().signal).catch(() => {});
  }

  return { job, running, error, motion, play };
}

export function VirtualNao({ turn, status, simulation, speechEnabled, synced, manualDisabled, onSpeak, onStop }: {
  turn?: WebotsCue;
  status?: WebotsStatus;
  simulation: ReturnType<typeof useWebotsMotion>;
  speechEnabled: boolean;
  synced: boolean;
  manualDisabled: boolean;
  onSpeak: (motion: WebotsPlayback) => void;
  onStop: () => void;
}) {
  const { job, running, error, motion, play } = simulation;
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
    <button className="secondary" type="button" disabled={!ready || running || synced || manualDisabled}
      onClick={() => { if (turn) play(turn); }}>
      Play in Webots
    </button>
    {status?.connected && turn && !supported && <p>No Webots clip for this gesture.</p>}
    <span role="status" aria-label="Webots playback">{error ||
      (job ? job.state + (job.simulated_ms ? ' · ' + job.simulated_ms + ' ms simulated' : '') : '')}</span>
  </section>;
}
