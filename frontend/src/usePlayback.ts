import { useEffect, useRef, useState } from 'react';
import { approvedGesture, type Motion } from './gestureClips';

type Trace = { label: string; ms: number };
type Cue = { reply: string; gesture: { id: string; duration_ms: number }; robot_event: { status: string } };
type Run = {
  token: number; timestamp: number; speech: boolean; motion: boolean;
  utterance?: SpeechSynthesisUtterance; speechTimer?: number; motionTimer?: number;
};

export function usePlayback() {
  const active = useRef<Run | null>(null);
  const sequence = useRef(0);
  const [motion, setMotion] = useState<Motion | null>(null);
  const [status, setStatus] = useState('idle');
  const [trace, setTrace] = useState<Trace[]>([]);
  const [speaking, setSpeaking] = useState(false);
  const supported = 'speechSynthesis' in window && 'SpeechSynthesisUtterance' in window;

  function record(run: Run, label: string) {
    const ms = Math.round(performance.now() - run.timestamp);
    setTrace(previous => [...previous, { label, ms }]);
  }

  function cancel(show = true) {
    const run = active.current;
    if (!run) return;
    active.current = null;
    window.clearTimeout(run.speechTimer);
    window.clearTimeout(run.motionTimer);
    if (run.utterance && run.speech) window.speechSynthesis.cancel();
    if (show) {
      if (run.motion) record(run, 'Gesture cancelled');
      record(run, 'Playback interrupted');
      setMotion(null);
      setSpeaking(false);
      setStatus('cancelled');
    }
  }

  useEffect(() => () => cancel(false), []);

  function complete(run: Run) {
    if (run.speech || run.motion) return;
    active.current = null;
    record(run, 'Playback completed');
  }

  function animation(token: number, event: 'started' | 'finished' | 'unavailable') {
    const run = active.current;
    if (!run?.motion || run.token !== token) return;
    if (event === 'started') {
      record(run, 'Gesture started');
      return;
    }
    window.clearTimeout(run.motionTimer);
    run.motion = false;
    setMotion(null);
    record(run, event === 'finished' ? 'Gesture completed' : 'Gesture unavailable');
    complete(run);
  }

  function play(cue: Cue, speech: boolean, voice?: SpeechSynthesisVoice) {
    cancel();
    const run: Run = { token: ++sequence.current, timestamp: performance.now(), speech, motion: false };
    active.current = run;
    setTrace([]);

    function gesture() {
      const approved = approvedGesture(cue.gesture.id, cue.gesture.duration_ms);
      if (cue.robot_event.status !== 'executed' || !approved) {
        record(run, 'Gesture skipped');
        complete(run);
        return;
      }
      run.motion = true;
      record(run, 'Gesture requested');
      setMotion({ ...approved, token: run.token });
      run.motionTimer = window.setTimeout(
        () => animation(run.token, 'unavailable'), approved.duration + 1200,
      );
    }

    if (!speech) {
      setStatus('idle');
      gesture();
      return;
    }

    function finishSpeech(outcome: 'completed' | 'error' | 'cancelled', message: string) {
      if (active.current !== run || !run.speech) return;
      window.clearTimeout(run.speechTimer);
      run.speech = false;
      setSpeaking(false);
      setStatus(outcome);
      record(run, message);
      if (outcome !== 'completed' && run.motion) {
        window.clearTimeout(run.motionTimer);
        run.motion = false;
        setMotion(null);
        record(run, 'Gesture cancelled');
      }
      complete(run);
    }

    record(run, 'Speech requested');
    setStatus('waiting for speech');
    setSpeaking(true);
    try {
      const utterance = new SpeechSynthesisUtterance(cue.reply);
      run.utterance = utterance;
      utterance.lang = voice?.lang ?? 'en';
      if (voice) utterance.voice = voice;
      let started = false;
      function timeout(message: string) {
        finishSpeech('error', message);
        window.speechSynthesis.cancel();
      }
      utterance.onstart = () => {
        if (active.current !== run || !run.speech || started) return;
        started = true;
        window.clearTimeout(run.speechTimer);
        run.speechTimer = window.setTimeout(() => timeout('Speech completion timed out'), 60000);
        setStatus('speaking');
        record(run, 'Speech started');
        gesture();
      };
      utterance.onend = () => finishSpeech(started ? 'completed' : 'error',
        started ? 'Speech completed' : 'Speech ended before starting');
      utterance.onerror = ({ error }) => {
        const interrupted = error === 'canceled' || error === 'interrupted';
        finishSpeech(interrupted ? 'cancelled' : 'error', interrupted ? 'Speech interrupted' : 'Speech failed');
      };
      run.speechTimer = window.setTimeout(() => timeout('Speech did not start'), 5000);
      window.speechSynthesis.speak(utterance);
    } catch {
      finishSpeech('error', 'Speech unavailable');
    }
  }

  return { motion, animation, play, status, supported, speaking, trace, cancel };
}
