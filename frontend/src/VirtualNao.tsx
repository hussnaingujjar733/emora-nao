import { useEffect, useRef, useState } from 'react';
import { type WebotsPlayback } from './usePlayback';

import { playWebots, previewWebots, previewPose, runMotionCommand, type PoseProgram, type WebotsCue, type WebotsJob, type WebotsStatus } from './webots';

type WebotsJobRunner = (signal: AbortSignal, update: (job: WebotsJob) => void) => Promise<WebotsJob>;

const previews = [
  { id: 'NEUTRAL_01', label: 'Neutral' },
  { id: 'JOY_01', label: 'Joy' },
  { id: 'CONCERN_01', label: 'Concern' },
  { id: 'SURPRISE_01', label: 'Surprise' },
  { id: 'EXCITEMENT_01', label: 'Excitement' },
  { id: 'SADNESS_01', label: 'Sadness' },
];

export function useWebotsMotion() {
  const [job, setJob] = useState<WebotsJob>();
  const [running, setRunning] = useState(false);
  const [error, setError] = useState('');
  const active = useRef<AbortController | null>(null);

  useEffect(() => () => {
    const controller = active.current;
    active.current = null;
    controller?.abort();
  }, []);

  async function run(request: WebotsJobRunner, report: (event: 'started') => void, stop: AbortSignal) {
    if (active.current) throw new Error('The simulator is already running a gesture.');
    const controller = new AbortController();
    active.current = controller;
    const signal = AbortSignal.any([controller.signal, stop, AbortSignal.timeout(20000)]);
    setRunning(true);
    setJob(undefined);
    setError('');
    try {
      let sawStart = false;
      return await request(signal, current => {
        setJob(current);
        if (current.state === 'started' && !sawStart) {
          sawStart = true;
          report('started');
        }
      });
    } catch (failure) {
      if (active.current === controller) {
        setError(failure instanceof Error ? failure.message : 'Could not play in Webots.');
      }
      throw failure;
    } finally {
      if (active.current === controller) {
        active.current = null;
        setRunning(false);
      }
    }
  }

  function motion(cue: WebotsCue): WebotsPlayback {
    return async (speechRun, report, stop) => {
      const job = await run((signal, update) => playWebots(cue, speechRun, signal,
        current => update({ ...current, interaction_id: cue.interaction_id })), report, stop);
      if (job.state !== 'completed') throw new Error('Webots playback was interrupted.');
    };
  }

  function play(cue: WebotsCue) {
    void motion(cue)(null, () => {}, new AbortController().signal).catch(() => {});
  }

  function preview(gestureId: string) {
    void run((signal, update) => previewWebots(gestureId, signal, update),
      () => {}, new AbortController().signal).catch(() => {});
  }

  function command(text: string) {
    return run((signal, update) => runMotionCommand(text, signal, update), () => {}, new AbortController().signal);
  }

  function pose(program: PoseProgram) {
    return run((signal, update) => previewPose(program, signal, update), () => {}, new AbortController().signal);
  }

  function stop() {
    active.current?.abort();
  }

  return { job, running, error, motion, play, preview, command, pose, stop };
}

export function VirtualNao({ turn, status, simulation, speechEnabled, synced, manualDisabled, showPreviews, onSpeak, onStop }: {
  turn?: WebotsCue;
  status?: WebotsStatus;
  simulation: ReturnType<typeof useWebotsMotion>;
  speechEnabled: boolean;
  synced: boolean;
  manualDisabled: boolean;
  showPreviews: boolean;
  onSpeak: (motion: WebotsPlayback) => void;
  onStop: () => void;
}) {
  const { job, running, error, motion, play, preview } = simulation;
  const supported = turn && status?.gesture_ids.includes(turn.gesture.id);
  const ready = Boolean(supported && status?.connected);
  const availablePreviews = previews.filter(gesture => status?.gesture_ids.includes(gesture.id));
  return <section className="simulator-strip" aria-label="Webots NAO">
    <div><strong>Webots NAO</strong>
      <p>{status?.connected ? 'Virtual controller connected'
        : status?.enabled ? 'Waiting for virtual controller' : 'Simulator bridge offline'}</p>
      {status?.connected && status.motion_profile && <p>{status.motion_profile === 'expressive-v2' ? 'Expressive motion' : 'Baseline motion'}</p>}
    </div>
    {turn && <>
      <button className="secondary" type="button" disabled={!synced && (!ready || !speechEnabled || running)}
        onClick={() => { if (synced) onStop(); else onSpeak(motion(turn)); }}>
        {synced ? 'Stop combined playback' : 'Speak and move in Webots'}
      </button>
      <button className="secondary" type="button" disabled={!ready || running || synced || manualDisabled}
        onClick={() => play(turn)}>
        Play in Webots
      </button>
    </>}
    {running && !synced && <button className="secondary" type="button" onClick={simulation.stop}>Stop motion</button>}
    {status?.connected && turn && !supported && <p>No Webots clip for this gesture.</p>}
    <span role="status" aria-label="Webots playback">{error ||
      (job ? job.state + (job.expression_clip_name ? ' · ' + job.expression_clip_name : '')
        + (job.simulated_ms ? ' · ' + job.simulated_ms + ' ms simulated' : '') : '')}</span>
    {showPreviews && availablePreviews.length > 0 && <fieldset className="gesture-preview"
      disabled={!status?.connected || running || synced || manualDisabled}>
      <legend>Preview NAO gestures</legend>
      <div className="gesture-buttons">
        {availablePreviews.map(gesture => <button key={gesture.id} type="button" className="secondary"
          data-playing={running && job?.gesture_id === gesture.id} onClick={() => preview(gesture.id)}>
          {gesture.label}
        </button>)}
      </div>
    </fieldset>}
  </section>;
}
