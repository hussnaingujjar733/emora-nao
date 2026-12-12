import { useEffect, useRef, useState } from 'react';

const formats = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];
const limit = 2 * 1024 * 1024;
type Status = 'idle' | 'requesting permission' | 'recording' | 'finishing' | 'transcribing' | 'ready' | 'cancelled' | 'error';
type Job = { stream?: MediaStream; recorder?: MediaRecorder; timer?: number; abort: AbortController };
type Transcript = { text: string; audio_ms: number; transcription_ms: number };

function release(job: Job) {
  window.clearTimeout(job.timer);
  job.stream?.getTracks().forEach(track => track.stop());
}

export function useMicrophone(onTranscript: (result: Transcript) => void, recordingLimitMs = 19000) {
  const active = useRef<Job | null>(null);
  const [status, setStatus] = useState<Status>('idle');
  const [error, setError] = useState('');
  const supported = window.isSecureContext && typeof navigator.mediaDevices?.getUserMedia === 'function' && typeof window.MediaRecorder === 'function';

  function dispose() {
    const job = active.current;
    active.current = null;
    if (!job) return;
    job.abort.abort();
    if (job.recorder && job.recorder.state !== 'inactive') job.recorder.stop();
    release(job);
  }

  useEffect(() => dispose, []);

  function fail(job: Job, description: string) {
    if (active.current !== job) return;
    dispose();
    setError(description);
    setStatus('error');
  }

  async function transmit(job: Job, audio: Blob) {
    release(job);
    if (active.current !== job) return;
    if (!audio.size) {
      fail(job, 'The recording was empty. Try again or type your message.');
      return;
    }
    setStatus('transcribing');
    try {
      const response = await fetch('/api/transcriptions', {
        method: 'POST', body: audio, signal: AbortSignal.any([job.abort.signal, AbortSignal.timeout(20000)]),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Transcription failed.');
      if (active.current === job) {
        active.current = null;
        setStatus('ready');
        onTranscript(result);
      }
    } catch (failure) {
      fail(job, failure instanceof Error ? failure.message : 'Transcription failed. You can still type.');
    }
  }

  function stop() {
    const job = active.current;
    if (job?.recorder?.state !== 'recording') return;
    window.clearTimeout(job.timer);
    setStatus('finishing');
    job.recorder.stop();
  }

  async function start() {
    if (!supported || active.current) return;
    const job: Job = { abort: new AbortController() };
    active.current = job;
    setError('');
    setStatus('requesting permission');
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      job.stream = stream;
      if (active.current !== job) {
        release(job);
        return;
      }
      const mimeType = formats.find(format => MediaRecorder.isTypeSupported(format));
      const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : {});
      job.recorder = recorder;
      const chunks: Blob[] = [];
      let bytes = 0;
      recorder.ondataavailable = ({ data }) => {
        if (active.current !== job || !data.size) return;
        bytes += data.size;
        if (bytes > limit) fail(job, 'Recording exceeds 2 MiB. Try a shorter message.');
        else chunks.push(data);
      };
      recorder.onstop = () => {
        if (active.current === job) {
          void transmit(job, new Blob(chunks, { type: recorder.mimeType || chunks[0]?.type }));
        }
      };
      recorder.onerror = () => fail(job, 'The microphone stopped unexpectedly. Try again or type your message.');
      for (const track of stream.getAudioTracks()) {
        track.addEventListener('ended', () => fail(job, 'The microphone disconnected.'), { once: true });
      }
      recorder.start(250);
      setStatus('recording');
      job.timer = window.setTimeout(stop, recordingLimitMs);
    } catch (failure) {
      const reason = failure instanceof DOMException ? failure.name : '';
      fail(job, reason === 'NotAllowedError' ? 'Microphone permission was denied. Allow access in your browser or type your message.'
        : reason === 'NotFoundError' ? 'No microphone was found. You can still type.'
        : 'Could not start recording. Check your microphone or type your message.');
    }
  }

  function cancel() {
    dispose();
    setError('');
    setStatus('cancelled');
  }

  return { status, error, supported, busy: Boolean(active.current), start, stop, cancel };
}
