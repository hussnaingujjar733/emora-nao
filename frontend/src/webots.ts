import { useEffect, useState } from 'react';

export type WebotsCue = { session_id: string; interaction_id: string; gesture: { id: string } };
export type WebotsStatus = { enabled: boolean; connected: boolean; gesture_ids: string[]; browser_view?: boolean; camera_controls?: boolean; motion_profile?: string };
export type WebotsJob = {
  id: string;
  state: 'queued' | 'claimed' | 'started' | 'completed' | 'error';
  simulated_ms?: number;
  gesture_id?: string;
  motion_profile?: string;
  preview?: boolean;
};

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
        const result = await fetchWebotsStatus(abort.signal);
        if (!abort.signal.aborted) setStatus(result);
      } catch {
        if (!abort.signal.aborted) setStatus(undefined);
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
    { speech_run_id: speechRun }, signal, update);
}

export function previewWebots(gestureId: string, signal: AbortSignal, update: (job: WebotsJob) => void) {
  const base = '/api/simulator/previews';
  return runWebotsJob(base, base + '/', { gesture_id: gestureId }, signal,
    job => update({ ...job, gesture_id: gestureId, preview: true }));
}

async function runWebotsJob(
  queueUrl: string, progressBase: string, payload: Record<string, string | null>,
  signal: AbortSignal, update: (job: WebotsJob) => void,
) {
  const response = await fetch(queueUrl, {
    method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const queued = await response.json();
  if (!response.ok) throw new Error(queued.detail ?? 'Could not start Webots gesture.');
  let current: WebotsJob = queued;
  signal.throwIfAborted();
  update(current);
  while (['queued', 'claimed', 'started'].includes(current.state)) {
    await new Promise(resolve => window.setTimeout(resolve, 200));
    const reply = await fetch(progressBase + current.id, { signal });
    if (!reply.ok) throw new Error('Could not read the Webots job status.');
    current = await reply.json();
    signal.throwIfAborted();
    update(current);
  }
  if (current.state !== 'completed') throw new Error('Webots did not complete the gesture.');
  return current;
}
