import { useEffect, useState } from 'react';

export type WebotsCue = { session_id: string; interaction_id: string; gesture: { id: string }; expression_clip_id?: string };
export type WebotsStatus = { enabled: boolean; connected: boolean; gesture_ids: string[]; browser_view?: boolean; camera_controls?: boolean; motion_tools?: boolean; motion_profile?: string };
export type WebotsJob = {
  id: string;
  state: 'queued' | 'claimed' | 'started' | 'cancelling' | 'completed' | 'cancelled' | 'error';
  simulated_ms?: number;
  gesture_id?: string;
  motion_profile?: string;
  preview?: boolean;
  expression_clip_name?: string;
  interaction_id?: string;
};

export type JointReading = { name: string; position: number | null; target: number | null; minimum: number; maximum: number };
export type BalanceReading = {
  roll: number | null; pitch: number | null; left_force: number | null; right_force: number | null; stable: boolean;
};
export type JointSnapshot = { joints: JointReading[]; balance?: BalanceReading | null };
export type PoseAxes = Record<string, [number, number]>;
export type PoseProgram = { duration_ms: number; frames: Record<string, number>[] };


export async function fetchWebotsStatus(signal: AbortSignal): Promise<WebotsStatus> {
  const response = await fetch('/api/simulator/status', { signal });
  if (!response.ok) throw new Error('Could not check the Webots connection.');
  return response.json();
}

export function useWebotsStatus() {
  const [status, setStatus] = useState<WebotsStatus>();
  useEffect(() => {
    const abort = new AbortController();
    async function refresh() {
      try {
        const result = await fetchWebotsStatus(AbortSignal.any([abort.signal, AbortSignal.timeout(1800)]));
        if (!abort.signal.aborted) setStatus(result);
      } catch {
        if (!abort.signal.aborted) setStatus(previous => previous?.connected ? { ...previous, connected: false } : previous);
      }
    }
    void refresh();
    const timer = window.setInterval(refresh, 2000);
    return () => { abort.abort(); window.clearInterval(timer); };
  }, []);
  return status;
}

export function playWebots(
  cue: WebotsCue, speechRun: string | null, signal: AbortSignal, update: (job: WebotsJob) => void,
) {
  const base = '/api/simulator/sessions/' + cue.session_id;
  return runWebotsJob(base + '/interactions/' + cue.interaction_id, base + '/jobs/',
    { speech_run_id: speechRun, ...(cue.expression_clip_id ? { expression_clip_id: cue.expression_clip_id } : {}) },
    signal, update);
}

export function previewWebots(gestureId: string, signal: AbortSignal, update: (job: WebotsJob) => void) {
  const base = '/api/simulator/previews';
  return runWebotsJob(base, base + '/', { gesture_id: gestureId }, signal,
    job => update({ ...job, gesture_id: gestureId, preview: true }));
}

export function runMotionCommand(text: string, signal: AbortSignal, update: (job: WebotsJob) => void) {
  return runWebotsJob('/api/simulator/commands', '/api/simulator/previews/', { text },
    signal, job => update({ ...job, preview: true }));
}

export function previewPose(pose: PoseProgram, signal: AbortSignal, update: (job: WebotsJob) => void) {
  return runWebotsJob('/api/simulator/poses', '/api/simulator/previews/', pose,
    signal, job => update({ ...job, preview: true }));
}

async function runWebotsJob(
  queueUrl: string, progressBase: string, payload: object,
  signal: AbortSignal, update: (job: WebotsJob) => void,
) {
  signal.throwIfAborted();
  const response = await fetch(queueUrl, {
    method: 'POST', signal: AbortSignal.timeout(6000), headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Could not start Webots motion.');
  let current: WebotsJob = result;
  const jobUrl = progressBase + current.id;

  async function observe(observation: AbortSignal) {
    while (['queued', 'claimed', 'started', 'cancelling'].includes(current.state)) {
      observation.throwIfAborted();
      await new Promise(resolve => window.setTimeout(resolve, 100));
      const reply = await fetch(jobUrl, { signal: observation, cache: 'no-store' });
      if (!reply.ok) throw new Error('Could not read the Webots job status.');
      current = await reply.json();
      observation.throwIfAborted();
      update(current);
    }
  }

  update(current);
  try {
    await observe(signal);
  } catch (failure) {
    const stopping = AbortSignal.timeout(8000);
    const stop = await fetch(jobUrl + '/cancel', { method: 'POST', signal: stopping, keepalive: true });
    if (!stop.ok) throw new Error('Webots could not confirm the Stop request.');
    update({ ...current, state: 'cancelling' });
    await observe(stopping);
    if (!signal.aborted) throw failure;
  }
  if (current.state !== 'completed' && current.state !== 'cancelled') {
    throw new Error('Webots did not complete the motion.');
  }
  return current;
}
