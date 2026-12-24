import { useEffect, useRef, useState } from 'react';

const formats = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus', 'audio/mp4'];
const limit = 2 * 1024 * 1024;
const speechEnergy = 0.015 ** 2;
type Status = 'idle' | 'requesting permission' | 'recording' | 'finishing' | 'transcribing' | 'ready' | 'cancelled' | 'error';
type Job = {
  stream?: MediaStream;
  recorder?: MediaRecorder;
  timer?: number;
  detection?: { source: MediaStreamAudioSourceNode; frame: number };
  abort: AbortController;
};
type Transcript = { text: string; audio_ms: number; transcription_ms: number; recognizer?: string; voice_energy: number };

function stopDetection(job: Job) {
  if (!job.detection) return;
  window.cancelAnimationFrame(job.detection.frame);
  job.detection.source.disconnect();
  job.detection = undefined;
}

function release(job: Job) {
  window.clearTimeout(job.timer);
  stopDetection(job);
  job.stream?.getTracks().forEach(track => track.stop());
}

export function useMicrophone(
  onTranscript: (result: Transcript) => void, recordingLimitMs = 19000, deviceId = '',
) {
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
    stopDetection(job);
    setStatus('finishing');
    job.recorder.stop();
  }

  function detectSilence(job: Job, context: AudioContext, stream: MediaStream) {
    const source = context.createMediaStreamSource(stream);
    const analyser = context.createAnalyser();
    analyser.fftSize = 1024;
    source.connect(analyser);
    const samples = new Float32Array(analyser.fftSize);
    let previous = performance.now();
    let lastVoice = previous;
    let voicedMs = 0;
    const detection = { source, frame: window.requestAnimationFrame(check) };
    job.detection = detection;

    function check(now: number) {
      if (active.current !== job) return;
      analyser.getFloatTimeDomainData(samples);
      const energy = samples.reduce((sum, sample) => sum + sample * sample, 0) / samples.length;
      if (energy >= speechEnergy) {
        voicedMs += Math.min(now - previous, 100);
        lastVoice = now;
      }
      previous = now;
      if (voicedMs >= 150 && now - lastVoice >= 750) stop();
      else detection.frame = window.requestAnimationFrame(check);
    }

    return () => {
      if (voicedMs >= 150) stop();
      else fail(job, 'No speech detected. Start hands-free again when you are ready.');
    };
  }

  async function start(context?: AudioContext) {
    if (!supported || active.current) return;
    const job: Job = { abort: new AbortController() };
    active.current = job;
    setError('');
    setStatus('requesting permission');
    try {
      if (context?.state === 'suspended') await context.resume();
      if (active.current !== job) return;
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, ...(deviceId ? { deviceId: { exact: deviceId } } : {}) },
      });
      job.stream = stream;
      if (active.current !== job) {
        release(job);
        return;
      }
      if (context && context.state !== 'running') {
        fail(job, 'Automatic voice detection could not start. Try recording manually.');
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
      const finish = context ? detectSilence(job, context, stream) : stop;
      job.timer = window.setTimeout(finish, recordingLimitMs);
    } catch (failure) {
      const reason = failure instanceof DOMException ? failure.name : '';
      fail(job, reason === 'NotAllowedError' ? 'Microphone permission was denied. Allow access in your browser or type your message.'
        : deviceId && (reason === 'NotFoundError' || reason === 'OverconstrainedError')
          ? 'The selected microphone is unavailable. Select another microphone or use the default.'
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
