import { useEffect, useRef, useState } from 'react';
import { useMicrophone } from './useMicrophone';
import { usePlayback, type WebotsPlayback } from './usePlayback';
import { fetchWebotsStatus, playWebots, type WebotsCue } from './webots';

const phrase = 'I passed my exam!';
type Cue = WebotsCue & {
  reply: string;
  gesture: WebotsCue['gesture'] & { duration_ms: number };
  robot_event: { status: string };
};
type Answer = 'yes' | 'no' | '';
type SimulatorCheck = { status: string; passed?: boolean; simulatedMs?: number };

function normalized(text: string) {
  return text.toLowerCase().replace(/[^a-z\s]/g, ' ').trim().replace(/\s+/g, ' ');
}

export function SetupCheck({ voice, microphoneId, mode, onClose }: {
  mode: 'demo' | 'study';
  voice?: SpeechSynthesisVoice; microphoneId: string; onClose: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const request = useRef<AbortController | null>(null);
  const [recordingChecked, setRecordingChecked] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [simulator, setSimulator] = useState<SimulatorCheck>({ status: 'Not started' });
  const [preparing, setPreparing] = useState(false);
  const [playbackAttempted, setPlaybackAttempted] = useState(false);
  const [playbackError, setPlaybackError] = useState('');
  const [heard, setHeard] = useState<Answer>('');
  const [saw, setSaw] = useState<Answer>('');
  const playback = usePlayback(() => {});
  const microphone = useMicrophone(result => {
    setRecordingChecked(true);
    setTranscript(result.text);
    void testPlayback();
  }, 4500, microphoneId);

  useEffect(() => {
    dialog.current?.showModal();
    void microphone.start();
    return () => request.current?.abort();
  }, []);

  function close() {
    request.current?.abort();
    microphone.cancel();
    playback.cancel();
    dialog.current?.close();
    onClose();
  }

  async function testPlayback() {
    if (request.current && !request.current.signal.aborted) return;
    const controller = new AbortController();
    request.current = controller;
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(22000)]);
    playback.reset();
    setPreparing(true);
    setPlaybackAttempted(true);
    setPlaybackError('');
    setSimulator({ status: 'Checking connection' });
    setHeard('');
    setSaw('');
    try {
      const [response, status] = await Promise.all([
        fetch('/api/interactions', {
          method: 'POST', signal, headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ text: phrase, condition: 'C', mode, scenario_id: 'device-setup-v1' }),
        }),
        fetchWebotsStatus(signal).catch(() => null),
      ]);
      if (!response.ok) throw new Error('The Studio did not prepare a test reply.');
      const cue: Cue = await response.json();
      signal.throwIfAborted();
      const supported = status?.connected && status.gesture_ids.includes(cue.gesture.id);
      setSimulator({ status: supported ? 'Ready for playback' : 'Webots unavailable. Start the local Webots launcher.' });
      const motion: WebotsPlayback = async (_speechRun, report, stop) => {
        if (!supported) return;
        const motionSignal = AbortSignal.any([controller.signal, stop, AbortSignal.timeout(20000)]);
        setSimulator({ status: 'Waiting for Webots motion' });
        let started = false;
        try {
          const result = await playWebots(cue, null, motionSignal, job => {
            if (job.state === 'started' && !started) {
              started = true;
              setSimulator({ status: 'Simulator reported motion start' });
              report('started');
            }
          });
          setSimulator({ status: 'Simulator reported motion completed', passed: true, simulatedMs: result.simulated_ms });
        } catch (failure) {
          if (!controller.signal.aborted && !stop.aborted) {
            setSimulator({ status: failure instanceof Error ? failure.message : 'Webots motion failed.', passed: false });
          }
          throw failure;
        }
      };
      if (playback.supported) playback.play(cue, true, voice, supported ? motion : 'none');
      else if (supported) await motion(null, () => {}, controller.signal);
    } catch (failure) {
      if (!controller.signal.aborted) {
        setPlaybackError(failure instanceof Error ? failure.message : 'Could not test playback.');
        setSimulator(previous => previous.status === 'Checking connection'
          ? { status: 'Webots test could not start.' } : previous);
      }
    } finally {
      if (request.current === controller) request.current = null;
      if (!controller.signal.aborted) setPreparing(false);
    }
  }

  const matched = recordingChecked && normalized(transcript) === normalized(phrase);
  const speechCompleted = playback.trace.some(item => item.label === 'Speech completed');
  const speechStarted = playback.trace.some(item => item.label === 'Speech started');
  const busy = preparing || playback.speaking || playback.webotsActive;
  const speechStatus = speechCompleted ? 'Browser reported speech completed'
    : !playback.supported ? 'Speech synthesis unavailable'
    : !playbackAttempted ? 'Not started'
    : playback.status === 'error' ? 'Speech did not complete'
    : speechStarted ? 'Speaking'
    : busy ? 'Waiting for speech' : 'Speech test did not start';

  function download() {
    const report = {
      type: 'device_setup_check',
      checked_at: new Date().toISOString(),
      microphone: recordingChecked ? 'recorded' : microphone.error ? 'failed' : 'not_verified',
      transcription: recordingChecked ? matched ? 'matched' : 'mismatch' : 'not_verified',
      speech_browser_event: speechCompleted ? 'completed'
        : !playback.supported ? 'unavailable' : playbackAttempted ? 'not_completed' : 'not_verified',
      webots: simulator,
      audible_speech_confirmed: heard ? heard === 'yes' : null,
      perceived_synchronization_confirmed: saw ? saw === 'yes' : null,
      events: playback.trace,
    };
    const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' }));
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = 'emora-setup-check.json';
    anchor.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return <dialog className="setup-check" ref={dialog} aria-labelledby="setup-title"
    onCancel={event => { event.preventDefault(); close(); }}>
    <div className="panel-header">
      <div><h2 id="setup-title">Check my setup</h2><p>Microphone, speech and virtual NAO</p></div>
      <button type="button" className="secondary" onClick={close}>Close</button>
    </div>
    <div className="setup-check-body">
      <p>Allow the microphone, then say <strong>“{phrase}”</strong> when recording starts.</p>
      <dl className="setup-results" aria-label="Device check results" aria-live="polite">
        <div><dt>Microphone</dt><dd>{recordingChecked ? 'Recording received'
          : !microphone.supported ? 'Microphone unavailable'
          : microphone.status === 'ready' ? 'Recording received' : microphone.status}</dd></div>
        <div><dt>Transcription</dt><dd>{recordingChecked ? matched ? 'Phrase matched' : 'Phrase did not match'
          : microphone.status === 'transcribing' ? 'Checking phrase' : 'Not verified'}</dd></div>
        <div><dt>Speech</dt><dd>{speechStatus}</dd></div>
        <div><dt>Webots</dt><dd>{simulator.status}{simulator.simulatedMs ? ' · ' + simulator.simulatedMs + ' ms simulated' : ''}</dd></div>
      </dl>
      {recordingChecked && <p>Heard text: {transcript || 'No text detected'}</p>}
      {microphone.error && <p className="error" role="alert">{microphone.error}</p>}
      {playbackError && <p className="error" role="alert">{playbackError}</p>}
      <div className="audio-controls">
        {microphone.status === 'recording' && <button className="secondary" onClick={microphone.stop}>Finish recording</button>}
        {!microphone.busy && !busy && microphone.supported && (!recordingChecked || !matched) &&
          <button className="secondary" onClick={() => {
            setRecordingChecked(false);
            setTranscript('');
            void microphone.start();
          }}>Retry microphone</button>}
        {!microphone.busy && !busy && <button className="secondary" onClick={() => void testPlayback()}>
          {playbackAttempted ? 'Play test again' : 'Continue with playback'}
        </button>}
      </div>
      {(speechStarted || simulator.passed) && <div className="setup-answers">
        {speechStarted && <label>Did you hear the reply?
          <select value={heard} onChange={event => setHeard(event.target.value as Answer)}>
            <option value="">Select</option><option value="yes">Yes</option><option value="no">No</option>
          </select>
        </label>}
        {speechStarted && simulator.passed && <label>Did NAO move around the start of speech?
          <select value={saw} onChange={event => setSaw(event.target.value as Answer)}>
            <option value="">Select</option><option value="yes">Yes</option><option value="no">No</option>
          </select>
        </label>}
      </div>}
      <button className="secondary" disabled={microphone.busy || busy} onClick={download}>Download setup report</button>
    </div>
  </dialog>;
}
