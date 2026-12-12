import { WebotsView } from './WebotsView';
import { useWebotsStatus } from './webots';
import { SetupCheck } from './SetupCheck';
import { VirtualNao } from './VirtualNao';
import { ResearchLab, loadHistory, saveHistory, type Pilot } from './ResearchLab';
import { useEffect, useRef, useState, type FormEvent } from 'react';
import { createRoot } from 'react-dom/client';
import { Robot } from './Robot';
import { useMicrophone } from './useMicrophone';
import { usePlayback, type WebotsPlayback } from './usePlayback';
import './style.css';

type Turn = {
  interaction_id: string;
  session_id: string;
  reply: string;
  provider: string;
  interpretation: { emotion: string; uncertain: boolean; correction: boolean; clarification: string | null };
  previous_emotion: string | null;
  robot_expression: string;
  gesture: { id: string; duration_ms: number };
  robot_event: { status: string };
  metrics: { response_ms: number; dialogue_ms: number; transcription_ms: number | null; clarification: boolean; repair: boolean };
};
type Message = { text: string; turn: Turn };
type Health = 'checking' | 'online' | 'offline';
const examples = ['I passed my exam!', 'I failed my exam.', "Actually, I’m relieved!"];

function Studio() {
  const [health, setHealth] = useState<Health>('checking');
  const [provider, setProvider] = useState('deterministic_demo');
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
  const [avatar, setAvatar] = useState(false);
  const liveView = simulator?.browser_view && !avatar;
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
  const [recognitionMs, setRecognitionMs] = useState<number | null>(null);
  const microphone = useMicrophone(result => {
    setText(result.text.slice(0, 2000));
    setRecognitionMs(result.transcription_ms);
    input.current?.focus();
  });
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
      setHealth('online');
    }).catch(() => { if (!controller.signal.aborted) setHealth('offline'); });
    return () => controller.abort();
  }, []);
  useEffect(() => { if (log.current) log.current.scrollTop = log.current.scrollHeight; }, [messages]);

  function resetSession() {
    playback.reset();
    session.current = null;
    setMessages([]);
    setText('');
    setRecognitionMs(null);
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

  async function send(event: FormEvent) {
    event.preventDefault();
    const message = text.trim();
    if (!message || pending || microphone.busy) return;
    if (pilot && message !== pilot.scenario.turns[messages.length]) {
      setError('Use the next scenario prompt exactly as shown.');
      return;
    }
    playback.cancel();
    setError('');
    setPending(true);
    try {
      const response = await fetch('/api/interactions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          text: message, condition, transcription_ms: recognitionMs,
          ...(pilot ? { scenario_id: pilot.scenario.id } : {}),
          ...(session.current ? { session_id: session.current } : {}),
        }),
        signal: AbortSignal.timeout(12000),
      });
      if (!response.ok) throw new Error('The studio could not process this message. Try again.');
      const turn: Turn = await response.json();
      session.current = turn.session_id;
      if (pilot && messages.length + 1 === pilot.scenario.turns.length) {
        const scenarioId = pilot.scenario.id;
        const prior = history[scenarioId]?.[pilot.condition] ?? [];
        const updated = { ...history, [scenarioId]: {
          ...history[scenarioId], [pilot.condition]: [turn.session_id, ...prior].slice(0, 25),
        } };
        setHistory(updated);
        saveHistory(updated);
      }
      setMessages(previous => [...previous, { text: message, turn }]);
      playback.play(turn, false);
      setText('');
      setRecognitionMs(null);
      setHealth('online');
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Interaction failed.');
    } finally {
      setPending(false);
    }
  }

  function playReply(webots?: WebotsPlayback) {
    if (!latest || !playback.supported) return;
    if (playback.speaking) playback.cancel();
    else playback.play(latest, true, voices.find(voice => voice.voiceURI === voiceId) ?? voices[0], webots);
  }

  const metrics = latest?.metrics;
  return <div className="studio">
    <header className="top"><div className="brand"><span className="logo" aria-hidden="true">◈</span> EMORA<span className="accent">·</span>NAO <span className="version">2.0</span></div>
      <div className="header-status"><span className={'health ' + health}><i />{health === 'online' ? 'API online' : health === 'offline' ? 'API offline' : 'Checking API'}</span><span className="mode">{provider === 'openai' ? 'OPENAI ENABLED' : 'DETERMINISTIC DEMO'}</span></div>
    </header>
    <main>
      <div className="intro setup-entry"><div><div className="kicker">HUMAN–ROBOT INTERACTION</div><h1>Research Studio</h1><p>Explore emotional interpretation, conversational repair, and expressive robot behaviour.</p></div>
        <button type="button" className="secondary" disabled={pending || microphone.busy || playback.webotsActive}
          onClick={() => { playback.cancel(); setSetupCheck(true); }}>Check my setup</button>
      </div>
      {setupCheck && <SetupCheck voice={voices.find(voice => voice.voiceURI === voiceId) ?? voices[0]}
        onClose={() => setSetupCheck(false)} />}
      <ResearchLab pilot={pilot} step={messages.length} history={history} busy={pending || microphone.busy}
        onStart={startPilot} onPrompt={prompt => { setText(prompt); setRecognitionMs(null); input.current?.focus(); }} />
      <div className="workspace">
        <section className="panel robot" aria-labelledby="robot-heading">
          <div className="panel-header">
            <div><h2 id="robot-heading">Robot viewport</h2><p>{liveView ? 'NAO V5 · Webots simulation' : 'Generic humanoid · Browser simulation'}</p></div>
            {simulator?.browser_view ? <button className="secondary" type="button" onClick={() => setAvatar(!avatar)}>
              {liveView ? 'Show browser avatar' : 'Show live Webots'}
            </button> : <span className="tag">MOCK ADAPTER</span>}
          </div>
          <div className="scene">{liveView ? <WebotsView /> : <>
            <Robot motion={playback.motion} onAnimation={playback.animation}/><span className="orbit-tip">Drag to orbit · Scroll to zoom</span>
          </>}</div>
          <div className="robot-footer"><div><span>EXPRESSION</span><strong>{latest?.robot_expression ?? 'neutral'}</strong></div><div><span>APPROVED VISUAL GESTURE</span><code>{latest?.gesture.id ?? 'NEUTRAL_01'}</code></div></div>
          <VirtualNao turn={latest} status={simulator} synced={playback.webotsActive}
            speechEnabled={playback.supported && !playback.speaking && !pending && !microphone.busy}
            onSpeak={playReply} onStop={() => playback.cancel()} />
        </section>
        <section className="panel conversation" aria-labelledby="conversation-heading">
          <div className="panel-header"><div><h2 id="conversation-heading">Conversation</h2><p>{provider === 'openai' ? 'Text interaction · OpenAI provider' : 'Text interaction · Demo provider'}</p></div>
            <div className="audio-controls">
              {voices.length > 1 && <select aria-label="Playback voice" value={voiceId} onChange={event => setVoiceId(event.target.value)}>
                <option value="">Default local voice</option>
                {voices.map(voice => <option key={voice.voiceURI} value={voice.voiceURI}>{voice.name}</option>)}
              </select>}
              <button type="button" className="secondary" disabled={!latest || !playback.supported || pending || microphone.busy}
                onClick={() => playReply()} title={playback.supported ? 'Play the latest reply' : 'Speech synthesis unavailable'}>
                {playback.speaking ? 'Stop audio' : 'Read reply'}
              </button>
            </div>
          </div>
          <div className="messages" ref={log} role="log" aria-label="Conversation transcript">
            {messages.length === 0 && <div className="empty"><span aria-hidden="true">✦</span><h3>Start a conversation</h3><p>Send a message or try an example below.</p></div>}
            {messages.map(({ text, turn }) => <div className="exchange" key={turn.interaction_id}>
              <div className="user-message">{text}</div>
              <div className="reply"><small>EMORA · {turn.provider === 'openai' ? 'OPENAI'
              : turn.provider === 'openai_policy_override' ? 'OPENAI · LOCAL POLICY'
              : turn.provider === 'scripted' ? 'SCRIPTED' : turn.provider === 'deterministic_fallback' ? 'DEMO FALLBACK' : 'DEMO'}</small><p>{turn.reply}</p></div>
            </div>)}
          </div>
          <div className="compose">
            <div className="examples">{examples.map(example => <button type="button" key={example} disabled={pending || microphone.busy} onClick={() => { setRecognitionMs(null); setText(example); input.current?.focus(); }}>{example}</button>)}</div>
            <div className="audio-controls">
              <button type="button" className="secondary" disabled={!microphone.supported || pending || (microphone.busy && microphone.status !== 'recording')}
                onClick={() => { if (microphone.status === 'recording') microphone.stop(); else { playback.cancel(); setRecognitionMs(null); void microphone.start(); } }}>
                {microphone.status === 'recording' ? 'Stop recording' : 'Record voice'}
              </button>
              {microphone.busy && <button type="button" className="secondary" onClick={microphone.cancel}>Cancel recording</button>}
              <span role="status" aria-label="Microphone status">{microphone.supported ? microphone.status : 'Microphone requires a supported browser and secure connection'}</span>
            </div>
            {microphone.error && <p className="error" role="alert">{microphone.error}</p>}
            <form onSubmit={send}><input readOnly={microphone.busy} ref={input} aria-label="Your message" placeholder="Type a message…" value={text} maxLength={2000} onChange={event => setText(event.target.value)} /><button className="send" disabled={pending || microphone.busy || !text.trim()}>{pending ? 'Sending…' : 'Send ↗'}</button></form>
            {error && <p className="error" role="alert">{error}</p>}
          </div>
        </section>
      </div>
      <section className="panel telemetry" aria-label="Latest interaction metrics">
        <div className="panel-header"><div><h2>Interaction telemetry</h2><p>{latest ? 'Latest logged turn' : 'Metrics appear after the first turn'}</p></div>
          <div className="audio-controls">
            <label htmlFor="condition">Condition</label>
            <select id="condition" value={condition} disabled={pending || microphone.busy || Boolean(latest) || Boolean(pilot)}
              onChange={event => setCondition(event.target.value)}>
              <option value="A">A · Scripted</option><option value="B">B · Neutral</option><option value="C">C · Adaptive</option>
            </select>
            {latest && <>
              <a href={'/api/sessions/' + latest.session_id + '/research?format=csv'}>CSV</a>
              <a href={'/api/sessions/' + latest.session_id + '/research'}>JSON</a>
              <button type="button" className="secondary" disabled={pending || microphone.busy} onClick={resetSession}>New session</button>
            </>}
          </div>
        </div>
        <dl>
          <div><dt>User emotion</dt><dd>{latest?.interpretation.emotion ?? '—'}</dd></div>
          <div><dt>Uncertainty</dt><dd>{latest ? latest.interpretation.uncertain ? 'Clarification requested' : 'No clarification' : '—'}</dd></div>
          <div><dt>Interaction repair</dt><dd>{latest?.metrics.repair ? latest.previous_emotion + ' → ' + latest.interpretation.emotion : latest ? 'None' : '—'}</dd></div>
          <div><dt>Mock execution</dt><dd>{latest?.robot_event.status ?? '—'}</dd></div>
          <div><dt>Response latency</dt><dd>{metrics ? metrics.response_ms.toFixed(1) + ' ms' : '—'}</dd></div>
        </dl>
        <div className="media-metrics">
          <div><h3>Voice transcription</h3><p>{(recognitionMs ?? metrics?.transcription_ms) == null ? 'No recording transcribed' : (recognitionMs ?? metrics?.transcription_ms)?.toFixed(1) + ' ms · offline recognition'}</p></div>
          <div><h3>Playback timeline</h3>
            <p role="status" aria-label="Speech status">{playback.status}{playback.status === 'error' ? ' · reply available as text' : ''}</p>
            <p role="status">{metricsError}</p><ol aria-label="Playback events">{playback.trace.map((event, index) => <li key={index}><time>{event.ms} ms</time> {event.label}</li>)}</ol>
          </div>
        </div>
      </section>
    </main>
  </div>;
}

createRoot(document.getElementById('root')!).render(<Studio />);
