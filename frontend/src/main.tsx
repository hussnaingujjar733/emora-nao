import { EmotionTrial, EvaluationResearch, ParticipantEntry } from './EmotionEvaluation';
import { loadExpressionAssignments } from './expressionClips';
import { MediaSettings } from './MediaSettings';
import { MotionStudio, type JointSelection } from './MotionStudio';
import { WebotsCameraControls } from './WebotsCameraControls';
import { WebotsView } from './WebotsView';
import { useWebotsStatus, type WebotsCue } from './webots';
import { SetupCheck } from './SetupCheck';
import { VirtualNao, useWebotsMotion } from './VirtualNao';
import { ResearchLab, loadHistory, rememberRun, saveHistory, type Condition, type Pilot } from './ResearchLab';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { Robot } from './Robot';
import { useMicrophone } from './useMicrophone';
import type { VisualAffect } from './faceAffect';
import { usePlayback, type WebotsPlayback } from './usePlayback';
import './style.css';

type Turn = {
  interaction_id: string;
  condition: Condition;
  scenario_id: string | null;
  model_pilot: boolean;
  mode: 'demo' | 'study';
  session_id: string;
  reply: string;
  provider: string;
  model: string | null;
  interpretation: { emotion: string; uncertain: boolean; correction: boolean; clarification: string | null };
  previous_emotion: string | null;
  robot_expression: string;
  gesture: { id: string; duration_ms: number };
  robot_event: { status: string };
  signals: { visual_cue: VisualAffect | null; visual_used: boolean; voice_energy: number | null };
  metrics: { response_ms: number; dialogue_ms: number; transcription_ms: number | null; clarification: boolean; repair: boolean;
    usage: { input_tokens: number; output_tokens: number; estimated_cost_usd: number | null } | null };
};
type Message = { text: string; turn: Turn };
type Health = 'checking' | 'online' | 'offline';
const examples = ['I passed my exam!', 'I failed my exam.', "Actually, I’m relieved!"];
const modes: Record<string, { label: string; caption: string }> = {
  openai: { label: 'OPENAI ENABLED', caption: 'OpenAI provider' },
  local_model: { label: 'LOCAL MODEL ENABLED', caption: 'Local language model' },
  deterministic_demo: { label: 'DETERMINISTIC DEMO', caption: 'Demo provider' },
};
const replyLabels: Record<string, string> = {
  openai: 'OPENAI', openai_policy_override: 'OPENAI · LOCAL POLICY',
  local_model: 'LOCAL MODEL', local_model_policy_override: 'LOCAL MODEL · ADAPTATION POLICY',
  scripted: 'SCRIPTED', deterministic_fallback: 'DEMO FALLBACK', deterministic_demo: 'DEMO',
};

function Studio() {
  const [health, setHealth] = useState<Health>('checking');
  const [provider, setProvider] = useState('');
  const [allowDemo, setAllowDemo] = useState(false);
  const sessionMode = allowDemo && provider === 'deterministic_demo' ? 'demo' : 'study';
  const [messages, setMessages] = useState<Message[]>([]);
  const [text, setText] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [pilot, setPilot] = useState<Pilot | null>(null);
  const [history, setHistory] = useState(loadHistory);
  const [condition, setCondition] = useState('C');
  const [metricsError, setMetricsError] = useState('');
  const [setupCheck, setSetupCheck] = useState(false);
  const simulator = useWebotsStatus();
  const simulation = useWebotsMotion();
  const [avatar, setAvatar] = useState(false);
  const [robotFocus, setRobotFocus] = useState(false);
  const [motionStudio, setMotionStudio] = useState(false);
  const [expressionAssignments, setExpressionAssignments] = useState(loadExpressionAssignments);
  const [jointSelection, setJointSelection] = useState<JointSelection>({ name: 'HeadYaw', source: 'editor' });
  const liveView = simulator?.browser_view && !avatar;
  const simulatorMoving = Boolean(liveView && simulation.running);
  const showMotionStudio = Boolean(liveView && simulator?.motion_tools && motionStudio);
  const playback = usePlayback((sessionId, metric) => {
    void fetch('/api/sessions/' + sessionId + '/playback', {
      method: 'PUT', keepalive: true, headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(metric),
    }).then(response => {
      if (!response.ok) throw new Error('Rejected');
    }).catch(() => setMetricsError('Playback timing could not be saved.'));
  });
  const [voiceId, setVoiceId] = useState('');
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const voice = voices.find(item => item.voiceURI === voiceId) ?? voices[0];
  const [recognitionMs, setRecognitionMs] = useState<number | null>(null);
  const [recognizer, setRecognizer] = useState<string>();
  const [handsFree, setHandsFree] = useState(false);
  const [reviewVoice, setReviewVoice] = useState(false);
  const [reviewing, setReviewing] = useState(false);
  const [microphoneId, setMicrophoneId] = useState('');
  const [voiceEnergy, setVoiceEnergy] = useState<number | null>(null);
  const voiceEnergyRef = useRef<number | null>(null);
  const visualAffectRef = useRef<VisualAffect | null>(null);
  const setVisualAffect = useCallback((cue: VisualAffect | null) => {
    visualAffectRef.current = cue;
  }, []);
  const voiceSession = useRef<AudioContext | null>(null);
  const submitting = useRef(false);
  const microphone = useMicrophone(result => {
    const activeVoice = voiceSession.current;
    setRecognizer(result.recognizer);
    voiceEnergyRef.current = result.voice_energy;
    setVoiceEnergy(result.voice_energy);
    if (activeVoice && !reviewVoice) {
      void submitTurn(result.text.slice(0, 2000), result.transcription_ms, activeVoice, result.voice_energy);
      return;
    }
    setText(result.text.slice(0, 2000));
    setRecognitionMs(result.transcription_ms);
    setReviewing(Boolean(activeVoice));
    if (!activeVoice) input.current?.focus();
  }, undefined, microphoneId);
  const session = useRef<string | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const log = useRef<HTMLDivElement>(null);
  const latest = messages.at(-1)?.turn;
  useEffect(() => {
    if (!playback.supported) return;
    const synth = window.speechSynthesis;
    const refresh = () => setVoices(synth.getVoices().filter(voice => voice.localService));
    refresh();
    synth.addEventListener('voiceschanged', refresh);
    return () => synth.removeEventListener('voiceschanged', refresh);
  }, [playback.supported]);

  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/health', { signal: controller.signal }).then(async response => {
      if (!response.ok) throw new Error('Health check failed');
      const status = await response.json();
      setProvider(status.provider);
      setAllowDemo(status.allow_demo === true);
      setHealth('online');
    }).catch(() => { if (!controller.signal.aborted) setHealth('offline'); });
    return () => controller.abort();
  }, []);
  useEffect(() => { if (reviewing) input.current?.focus(); }, [reviewing]);
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [messages]);
  useEffect(() => { saveHistory(history); }, [history]);

  function remember(scenario: string, mode: Condition, id: string) {
    setHistory(previous => rememberRun(previous, scenario, mode, id));
  }

  function canMoveInWebots(turn: Turn) {
    return simulator?.connected && turn.robot_event.status === 'executed'
      && simulator.gesture_ids.includes(turn.gesture.id);
  }

  function resetSession() {
    playback.reset();
    session.current = null;
    setMessages([]);
    setText('');
    setRecognitionMs(null);
    setRecognizer(undefined);
    voiceEnergyRef.current = null;
    setVoiceEnergy(null);
    setReviewing(false);
    setMetricsError('');
    setError('');
    setPilot(null);
  }

  function startPilot(next: Pilot) {
    resetSession();
    setPilot(next);
    setCondition(next.condition);
    setText(next.scenario.turns[0]);
    input.current?.focus();
  }

  function startHandsFree() {
    if (voiceSession.current || pending || microphone.busy || simulatorMoving || pilot || setupCheck) return;
    try {
      const context = new AudioContext();
      voiceSession.current = context;
      setHandsFree(true);
      setRecognitionMs(null);
      setError('');
      playback.reset();
      void microphone.start(context);
    } catch {
      setError('Hands-free voice could not start. You can still record manually or type.');
    }
  }

  function stopHandsFree(preserveMicError = false) {
    const context = voiceSession.current;
    voiceSession.current = null;
    setHandsFree(false);
    setReviewing(false);
    if (!preserveMicError) microphone.cancel();
    playback.cancel();
    if (context) void context.close().catch(() => {});
  }

  useEffect(() => {
    const context = voiceSession.current;
    if (!handsFree || !context) return;
    if (microphone.status === 'error') {
      stopHandsFree(true);
      return;
    }
    if (reviewing || pending || microphone.busy || playback.speaking || playback.webotsActive || simulation.running) return;
    if (playback.status === 'error') {
      stopHandsFree();
      setError('Hands-free stopped when playback failed. The reply is available as text.');
      return;
    }
    if (microphone.status === 'ready') {
      const resume = window.setTimeout(() => {
        if (voiceSession.current === context) void microphone.start(context);
      }, 250);
      return () => window.clearTimeout(resume);
    }
  }, [handsFree, reviewing, pending, microphone.status, microphone.busy, playback.speaking, playback.webotsActive, playback.status, simulation.running]);

  useEffect(() => {
    if (!handsFree) return;
    function onVisibilityChange() {
      if (document.hidden && voiceSession.current) stopHandsFree();
    }
    document.addEventListener('visibilitychange', onVisibilityChange);
    return () => document.removeEventListener('visibilitychange', onVisibilityChange);
  }, [handsFree]);

  useEffect(() => () => {
    const context = voiceSession.current;
    voiceSession.current = null;
    if (context) void context.close().catch(() => {});
  }, []);

  function send(event: FormEvent) {
    event.preventDefault();
    if (microphone.busy || simulatorMoving || (voiceSession.current && !reviewing)) return;
    if (reviewing && voiceSession.current) {
      if (!text.trim()) return;
      void submitTurn(text, recognitionMs, voiceSession.current, voiceEnergyRef.current);
      discardReview();
    } else {
      void submitTurn(text, recognitionMs, undefined, voiceEnergyRef.current);
    }
  }

  function discardReview() {
    setText('');
    setRecognitionMs(null);
    setReviewing(false);
    voiceEnergyRef.current = null;
    setVoiceEnergy(null);
  }

  async function submitTurn(inputText: string, transcriptionMs: number | null, voiceTurn?: AudioContext,
    recordedVoiceEnergy: number | null = voiceEnergyRef.current) {
    const message = inputText.trim();
    if (submitting.current || health === 'checking') return;
    if (!message) {
      if (voiceTurn) {
        stopHandsFree();
        setError('The microphone did not produce a transcript. Try hands-free again or type your message.');
      }
      return;
    }
    if (pilot && message !== pilot.scenario.turns[messages.length]) {
      setError('Use the next scenario prompt exactly as shown.');
      return;
    }
    playback.cancel();
    setError('');
    submitting.current = true;
    setPending(true);
    try {
      const response = await fetch('/api/interactions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: message, condition, transcription_ms: transcriptionMs,
          visual_cue: visualAffectRef.current,
          voice_energy: recordedVoiceEnergy,
          mode: pilot?.mode ?? sessionMode,
          ...(pilot ? { scenario_id: pilot.scenario.id } : {}),
          ...(session.current ? { session_id: session.current } : {}),
        }),
        signal: AbortSignal.timeout(provider === 'local_model' ? 22000 : 12000),
      });
      if (!response.ok) {
        const { detail } = await response.json().catch(() => ({}));
        throw new Error((typeof detail === 'string' ? detail : detail?.message) ||
          'The studio could not process this message. Try again.');
      }
      const turn: Turn = await response.json();
      session.current = turn.session_id;
      if (pilot && messages.length + 1 === pilot.scenario.turns.length) {
        remember(pilot.scenario.id, pilot.condition, turn.session_id);
      }
      setMessages(previous => [...previous, { text: message, turn }]);
      voiceEnergyRef.current = null;
      setVoiceEnergy(null);
      if (voiceTurn) {
        if (voiceSession.current === voiceTurn) playback.play(turn, true, voice, voiceTarget(turn));
      } else if (liveView) {
        playback.reset();
        if (canMoveInWebots(turn)) simulation.play(webotsCue(turn));
      } else playback.play(turn, false);
      if (!voiceTurn) {
        setText('');
        setRecognitionMs(null);
      }
      setHealth('online');
    } catch (failure) {
      if (voiceTurn && voiceSession.current === voiceTurn) stopHandsFree();
      setError(failure instanceof Error ? failure.message : 'Interaction failed.');
    } finally {
      submitting.current = false;
      setPending(false);
    }
  }

  function webotsCue(turn: Turn): WebotsCue {
    if (turn.condition !== 'C' || turn.scenario_id != null || turn.model_pilot || turn.interpretation.uncertain) return turn;
    const expression = turn.robot_expression === 'joy' && turn.interpretation.emotion === 'relief'
      ? 'relief' : turn.robot_expression;
    if (expression !== 'joy' && expression !== 'concern' && expression !== 'relief') return turn;
    return { ...turn, expression_clip_id: expressionAssignments[expression]?.id };
  }

  function voiceTarget(turn: Turn): WebotsPlayback | 'none' | undefined {
    if (liveView) return canMoveInWebots(turn) ? simulation.motion(webotsCue(turn)) : 'none';
  }

  function playReply(webots?: WebotsPlayback) {
    if (!latest || !playback.supported) return;
    if (playback.speaking) playback.cancel();
    else playback.play(latest, true, voice, webots ?? voiceTarget(latest));
  }

  const previewGesture = liveView && simulation.job?.preview && simulation.job.gesture_id
    && simulator?.gesture_ids.includes(simulation.job.gesture_id) ? simulation.job.gesture_id : undefined;
  const displayedClip = liveView && latest && simulation.job?.interaction_id === latest.interaction_id
    ? simulation.job?.expression_clip_name : undefined;
  const displayedExpression = previewGesture?.split('_')[0]?.toLowerCase() ?? latest?.robot_expression ?? 'neutral';
  const metrics = latest?.metrics;
  const demoActive = (pilot?.mode ?? sessionMode) === 'demo' || latest?.mode === 'demo';
  const mode = !demoActive && provider === 'deterministic_demo'
    ? { label: 'STUDY · MODEL REQUIRED', caption: 'Study requires an LLM' }
    : modes[provider];
  const handsFreeSupported = microphone.supported && playback.supported && typeof AudioContext === 'function';
  const voiceStatus = reviewing ? 'Review spoken text' : pending ? 'Preparing reply' : playback.speaking ? 'Speaking reply'
    : playback.webotsActive ? 'Waiting for Webots motion' : microphone.status === 'recording' ? 'Listening · pause to send'
    : microphone.status === 'transcribing' ? 'Transcribing' : microphone.status;
  return <div className="studio">
    <header className="top"><div className="brand"><span className="logo" aria-hidden="true">◈</span> EMORA<span className="accent">·</span>NAO <span className="version">2.0</span></div>
      <div className="header-status"><span className={'health ' + health}><i />{health === 'online' ? 'API online' : health === 'offline' ? 'API offline' : 'Checking API'}</span>{mode && <span className="mode">{mode.label}</span>}</div>
    </header>
    <main>
      {demoActive && <p className="demo-banner" role="note">DEMO MODE — NOT FOR PARTICIPANT DATA</p>}
      <div className="intro setup-entry"><div><h1>Research Studio</h1><p>Human–robot interaction, emotional adaptation and conversational repair.</p></div>
        <button type="button" className="secondary" disabled={pending || microphone.busy || simulation.running || playback.webotsActive || handsFree}
          onClick={() => { playback.cancel(); setSetupCheck(true); }}>Check my setup</button>
      </div>
      {setupCheck && <SetupCheck voice={voice} microphoneId={microphoneId} mode={sessionMode}
        onClose={() => setSetupCheck(false)} />}
      <nav className="studio-nav" aria-label="Studio sections">
        <a href="#interaction" onClick={() => { if (!simulation.running) setMotionStudio(false); }}>Live interaction</a>
        {liveView && simulator?.motion_tools && <button type="button" aria-pressed={showMotionStudio}
          disabled={handsFree || pending || microphone.busy || simulation.running || playback.webotsActive || Boolean(pilot) || setupCheck}
          onClick={() => { setMotionStudio(!motionStudio); setRobotFocus(false); }}>Motion Studio</button>}
        <a href="#experiments">Experiment Studio</a><a href="/?evaluate=research">Emotion Evaluation</a>
        <a href="#telemetry">Session metrics</a>
      </nav>
      <div className={robotFocus ? "workspace workspace--robot-focus" : "workspace"} id="interaction">
        <section className="panel robot" aria-labelledby="robot-heading">
          <div className="panel-header">
            <div><h2 id="robot-heading">Robot viewport</h2><p>{liveView ? 'NAO V5 · Webots simulation' : 'Generic humanoid · Browser simulation'}</p></div>
            <div className="viewport-actions">
              {simulator?.browser_view ? <>
                <button className="secondary" type="button" aria-pressed={robotFocus}
                  onClick={() => setRobotFocus(!robotFocus)}>{robotFocus ? 'Restore layout' : 'Enlarge robot'}</button>
                <button className="secondary" type="button" disabled={handsFree || simulation.running || showMotionStudio}
                  onClick={() => { playback.cancel(); setAvatar(!avatar); }}>
                  {liveView ? 'Show browser avatar' : 'Show live Webots'}
                </button>
              </> : simulator && <a className="secondary live-nao-link"
                href="https://github.com/hussnaingujjar733/emora-nao/blob/develop/emora-studio/README.md#launch-live-nao-in-codespaces"
                target="_blank" rel="noreferrer">Launch live NAO in Codespaces</a>}
            </div>
          </div>
          {simulator?.enabled && <VirtualNao turn={latest && webotsCue(latest)} status={simulator} simulation={simulation} synced={playback.webotsActive}
            speechEnabled={playback.supported && !playback.speaking && !pending && !microphone.busy && !handsFree}
            manualDisabled={handsFree || pending || microphone.busy || playback.speaking || setupCheck}
            showPreviews={Boolean(liveView && !pilot)}
            onSpeak={playReply} onStop={() => playback.cancel()} />}
          {liveView && simulator?.camera_controls && !pilot && <WebotsCameraControls />}
          <div className="scene">{liveView ? <WebotsView selectedJoint={jointSelection.name}
            onSelectJoint={showMotionStudio ? name => setJointSelection({ name, source: 'viewport' }) : undefined} /> : <>
            <Robot motion={playback.motion} onAnimation={playback.animation}/><span className="orbit-tip">Drag to orbit · Scroll to zoom</span>
          </>}</div>
          <div className="robot-footer">
            <div><span>{previewGesture ? 'PREVIEW EXPRESSION' : 'ROBOT EXPRESSION'}</span><strong>{displayedExpression}</strong></div>
            <div><span>{displayedClip ? 'REVIEWED WEBOTS CLIP' : 'APPROVED VISUAL GESTURE'}</span>
              <code>{displayedClip ?? previewGesture ?? latest?.gesture.id ?? 'NEUTRAL_01'}</code></div>
          </div>
        </section>
        {showMotionStudio ? <MotionStudio simulation={simulation} connected={Boolean(simulator?.connected)}
          selection={jointSelection} onSelect={setJointSelection}
          microphoneId={microphoneId} onMicrophoneChange={setMicrophoneId}
          assignments={expressionAssignments} onAssignmentsChange={setExpressionAssignments} />
          : <section className="panel conversation" aria-labelledby="conversation-heading">
          <div className="panel-header"><div><h2 id="conversation-heading">Conversation</h2><p>Text interaction · {mode?.caption ?? 'Study mode'}</p></div>
            <div className="audio-controls">
              {voices.length > 1 && <select aria-label="Playback voice" value={voiceId} onChange={event => setVoiceId(event.target.value)}>
                <option value="">Default local voice</option>
                {voices.map(voice => <option key={voice.voiceURI} value={voice.voiceURI}>{voice.name}</option>)}
              </select>}
              <button type="button" className="secondary" disabled={!latest || !playback.supported || pending || microphone.busy || ((simulatorMoving || handsFree) && !playback.speaking)}
                onClick={() => playReply()} title={playback.supported ? 'Play the latest reply' : 'Speech synthesis unavailable'}>
                {playback.speaking ? 'Stop audio' : 'Read reply'}
              </button>
            </div>
          </div>
          <div className="session-toolbar audio-controls">
            <label htmlFor="condition">Condition</label>
            <select id="condition" value={condition} disabled={pending || microphone.busy || handsFree || Boolean(latest) || Boolean(pilot)}
              onChange={event => setCondition(event.target.value)}>
              <option value="A">A · Scripted</option><option value="B">B · Neutral</option><option value="C">C · Adaptive</option>
            </select>
            {latest && <button type="button" className="secondary" disabled={pending || microphone.busy || handsFree} onClick={resetSession}>New session</button>}
          </div>
          <div className="messages" ref={log} role="log" aria-label="Conversation transcript">
            {messages.length === 0 && <div className="empty"><span aria-hidden="true">✦</span><h3>Start a conversation</h3><p>Send a message or try an example below.</p></div>}
            {messages.map(({ text, turn }) => <div className="exchange" key={turn.interaction_id}>
              <div className="user-message">{text}</div>
              <div className="reply"><small>EMORA · {replyLabels[turn.provider] ?? turn.provider}</small><p>{turn.reply}</p></div>
            </div>)}
          </div>
          <div className="compose">
            <div className="examples">{examples.map(example => <button type="button" key={example} disabled={pending || microphone.busy || handsFree} onClick={() => { setRecognitionMs(null); setText(example); input.current?.focus(); }}>{example}</button>)}</div>
            <div className="audio-controls">
              {handsFree ? <button type="button" className="secondary" onClick={() => stopHandsFree()}>Stop hands-free</button>
                : <>
                  <button type="button" className="secondary" disabled={!microphone.supported || pending || (microphone.busy && microphone.status !== 'recording')}
                    onClick={() => {
                      if (microphone.status === 'recording') microphone.stop();
                      else {
                        playback.cancel();
                        setRecognitionMs(null);
                        voiceEnergyRef.current = null;
                        setVoiceEnergy(null);
                        void microphone.start();
                      }
                    }}>
                    {microphone.status === 'recording' ? 'Stop recording' : 'Record voice'}
                  </button>
                  {microphone.busy && <button type="button" className="secondary" onClick={microphone.cancel}>Cancel recording</button>}
                  <button type="button" className="secondary" disabled={!handsFreeSupported || pending || microphone.busy || simulatorMoving || Boolean(pilot) || setupCheck}
                    onClick={startHandsFree}>Start hands-free</button>
                  <label><input type="checkbox" checked={reviewVoice} disabled={!handsFreeSupported || microphone.busy || Boolean(pilot)}
                    onChange={event => setReviewVoice(event.target.checked)} /> Review spoken turns</label>
                </>}
              {reviewing && <button className="secondary" type="button" onClick={discardReview}>Discard transcript</button>}
              <span role="status" aria-label={handsFree ? 'Hands-free status' : 'Microphone status'}>
                {handsFree ? voiceStatus : microphone.supported ? microphone.status : 'Microphone requires a supported browser and secure connection'}
              </span>
            </div>
            {microphone.error && <p className="error" role="alert">{microphone.error}</p>}
            <MediaSettings microphoneId={microphoneId} onMicrophoneChange={setMicrophoneId}
              onVisualAffect={setVisualAffect}
              microphoneBusy={microphone.busy || handsFree} recording={microphone.status === 'recording'}
              disabled={Boolean(pilot || setupCheck)} />
            <form onSubmit={send}><input readOnly={microphone.busy || (handsFree && !reviewing)} ref={input} aria-label="Your message" placeholder="Type a message…" value={text} maxLength={2000} onChange={event => setText(event.target.value)} /><button className="send" disabled={health === 'checking' || pending || microphone.busy || simulatorMoving || (handsFree && !reviewing) || !text.trim()}>{pending ? 'Sending…' : reviewing ? 'Send transcript' : 'Send'}</button></form>
            {error && <p className="error" role="alert">{error}</p>}
          </div>
        </section>}
      </div>
      <ResearchLab allowDemo={allowDemo} sessionMode={sessionMode} demoBannerVisible={demoActive} pilot={pilot} step={messages.length} history={history} busy={health === 'checking' || pending || microphone.busy || handsFree || showMotionStudio}
        onStart={startPilot} onPrompt={prompt => { setText(prompt); setRecognitionMs(null); input.current?.focus(); }} onRun={remember} />
      <section className="panel telemetry" id="telemetry" aria-label="Latest interaction metrics">
        <div className="panel-header"><div><h2>Interaction telemetry</h2><p>{latest ? 'Latest logged turn' : 'Metrics appear after the first turn'}</p></div>
          <div className="audio-controls">
            {latest && <>
              <a href={'/api/sessions/' + latest.session_id + '/research?format=csv'}>CSV</a>
              <a href={'/api/sessions/' + latest.session_id + '/research'}>JSON</a>
            </>}
          </div>
        </div>
        <dl>
          <div><dt>User emotion</dt><dd>{latest?.interpretation.emotion ?? '—'}</dd></div>
          <div><dt>Uncertainty</dt><dd>{latest ? latest.interpretation.uncertain ? 'Clarification requested' : 'No clarification' : '—'}</dd></div>
          <div><dt>Interaction repair</dt><dd>{latest?.metrics.repair ? latest.previous_emotion + ' → ' + latest.interpretation.emotion : latest ? 'None' : '—'}</dd></div>
          <div><dt>Mock execution</dt><dd>{latest?.robot_event.status ?? '—'}</dd></div>
          <div><dt>Backend response time</dt><dd>{metrics ? metrics.response_ms.toFixed(1) + ' ms' : '—'}</dd></div>
          <div><dt>Visual expression cue</dt><dd>{latest?.signals.visual_cue
            ? `${latest.signals.visual_cue.emotion} · score ${Math.round(latest.signals.visual_cue.score * 100)}%${latest.signals.visual_used ? ' · clarification' : ' · not used'}`
            : '—'}</dd></div>
        </dl>
        <div className="media-metrics">
          <div><h3>Voice transcription</h3><p>{(recognitionMs ?? metrics?.transcription_ms) == null ? 'No recording transcribed' : (recognitionMs ?? metrics?.transcription_ms)?.toFixed(1) + ' ms · offline recognition' + (recognizer ? ' · ' + recognizer : '')}</p></div>
          {(voiceEnergy ?? latest?.signals.voice_energy) != null && <div><h3>Voice level</h3>
            <p>{(voiceEnergy ?? latest?.signals.voice_energy)?.toFixed(4)} RMS · not an emotion label</p></div>}
          {latest?.model && <div><h3>Dialogue model</h3><p>{latest.model} · {metrics?.dialogue_ms.toFixed(1)} ms</p>
            {metrics?.usage && <p>{metrics.usage.input_tokens} input tokens · {metrics.usage.output_tokens} output tokens</p>}
            {latest.provider === 'deterministic_fallback' && <p>Deterministic fallback used</p>}
          </div>}
          <div><h3>Playback timeline</h3>
            <p role="status" aria-label="Speech status">{playback.status}{playback.status === 'error' ? ' · reply available as text' : ''}</p>
            <p role="status">{metricsError}</p><ol aria-label="Playback events">{playback.trace.map((event, index) => <li key={index}><time>{event.ms} ms</time> {event.label}</li>)}</ol>
          </div>
        </div>
      </section>
    </main>
  </div>;
}

const evaluation = new URLSearchParams(location.search).get('evaluate');
let page = <Studio />;
if (evaluation === 'research') page = <EvaluationResearch />;
else if (evaluation === 'participant') page = <ParticipantEntry />;
else if (evaluation) page = <EmotionTrial id={evaluation} />;
createRoot(document.getElementById('root')!).render(page);
