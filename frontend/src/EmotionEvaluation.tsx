import { useEffect, useRef, useState } from 'react';
import { flushSync } from 'react-dom';
import './evaluation.css';

const labels: Record<string, string> = {
  joy: 'Joy', concern: 'Concern', surprise: 'Surprise', excitement: 'Excitement',
  sadness: 'Sadness', neutral: 'Neutral', unclear: 'Unclear',
};
type Mode = 'rehearsal' | 'study';
type PackStatus = { version: string; trials: number; basis: string; roster_available: boolean };
type Progress = { id: string; mode: Mode; trial: number; total: number; choices: string[]; participant_code?: string };
type ActiveTrial = Progress & { complete: false; stage: 1 | 2; media: string };
type TrialState = ActiveTrial | (Progress & { complete: true });
type Observation = { answer?: string; confidence?: number; playback_failed?: true };
type Counts = { eligible: number; recovered: number };
type Summary = {
  strategies: Record<string, Counts & { initial: number; initial_correct: number }>;
  views: Record<string, Record<string, Counts>>;
  confusion: Record<'first' | 'second', Record<string, Record<string, number>>>;
  paired_runs: number;
  paired_difference: number | null;
  paired_interval: [number, number] | null;
  playback_failures: number;
};
type ObservationRow = {
  run_id: string; participant_code?: string; trial: number; intended: string; first_answer: string | null;
  second_answer: string | null; decision: string | null; failed_stage: number | null;
};
type Report = { version: string; runs: number; completed_runs: number; summary: Summary; trials: ObservationRow[] };
type Timing = { versions: { id: 'a' | 'b'; speech_offset_ms: number }[] };
const endpoint = '/api/evaluation';
const participantCodes = Array.from({ length: 10 }, (_, index) => `P${String(index + 1).padStart(2, '0')}`);

type ParticipantStatus = 'uninvited' | 'ready' | 'in_progress' | 'completed' | 'withdrawn';
type Roster = {
  total_trials: number;
  participants: { code: string; status: ParticipantStatus; completed_trials: number }[];
};
const participantStatus: Record<ParticipantStatus, string> = {
  uninvited: 'Awaiting invitation', ready: 'Ready', in_progress: 'In progress',
  completed: 'Completed', withdrawn: 'Withdrawn',
};

async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(endpoint + path, { cache: 'no-store', ...options });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === 'string' ? body.detail : 'The evaluation request failed.');
  }
  return response.json();
}

function Frame({ children, researcher = false }: { children: React.ReactNode; researcher?: boolean }) {
  return <main className="evaluation">
    <header className="evaluation-header">
      <span className="brand"><span className="logo" aria-hidden="true">◈</span> EMORA<span className="accent">·</span>NAO</span>
      {researcher && <a href="/">Research Studio</a>}
    </header>
    {children}
  </main>;
}

export function ParticipantEntry() {
  const invitationParams = new URLSearchParams(location.hash.slice(1));
  const assignedCode = invitationParams.get('code') || '';
  const mode: Mode = invitationParams.get('mode') === 'rehearsal' ? 'rehearsal' : 'study';
  const [code, setCode] = useState(participantCodes.includes(assignedCode) ? assignedCode : '');
  const [invitation, setInvitation] = useState(invitationParams.get('invite') || '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function start() {
    setBusy(true);
    setError('');
    try {
      const { id } = await api<{ id: string }>('/participants/join?mode=' + mode, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code, invitation: invitation.trim() }),
      });
      location.replace('/?evaluate=' + encodeURIComponent(id));
    } catch (failure) {
      setError((failure as Error).message);
      setBusy(false);
    }
  }

  return <Frame>
    <div className="evaluation-heading"><h1>{mode === 'rehearsal' ? 'Participant rehearsal' : 'Emotion evaluation'}</h1></div>
    <form className="panel evaluation-block evaluation-entry" onSubmit={event => {
      event.preventDefault();
      if (!busy && code && invitation.trim()) void start();
    }}>
      <h2>Participant task</h2>
      <p>You will watch two short silent robot clips in each of eight trials. After each clip, select the emotion you think
        the robot expressed. Choose <strong>Unclear</strong> if you cannot interpret the movement. If a clip does not play,
        select <strong>Report playback problem</strong>. You can stop at any time.</p>
      <label>Participant code <select required disabled={busy} value={code} onChange={event => setCode(event.target.value)}>
        <option value="">Select your assigned code</option>
        {participantCodes.map(value => <option key={value}>{value}</option>)}
      </select></label>
      <label>Invitation code <input type="password" required autoComplete="off" disabled={busy}
        value={invitation} onChange={event => setInvitation(event.target.value)} /></label>
      {error && <p className="evaluation-error" role="alert">{error}</p>}
      <button className="send" disabled={busy || !code || !invitation.trim()}>{busy ? 'Opening task…' : 'Start or resume task'}</button>
    </form>
  </Frame>;
}

function TrialStep({ trial, busy, useMp4, onUseMp4, onObserve }: {
  trial: ActiveTrial; busy: boolean; useMp4: boolean; onUseMp4: () => void;
  onObserve: (response: Observation) => void;
}) {
  const clip = useRef<HTMLVideoElement>(null);
  const [playing, setPlaying] = useState(false);
  const [watched, setWatched] = useState(false);
  const [failed, setFailed] = useState(false);
  const [failureReason, setFailureReason] = useState('');
  const [supportsVp9, setSupportsVp9] = useState(true);
  const [guess, setGuess] = useState('');
  const [confidence, setConfidence] = useState('');

  useEffect(() => {
    const media = clip.current;
    if (media) setSupportsVp9(media.canPlayType('video/webm; codecs="vp9"') !== '');
  }, [trial.media]);

  function reportPlaybackError() {
    const code = clip.current?.error?.code;
    const format = clip.current?.getAttribute('src')?.endsWith('?format=mp4') ? 'MP4' : 'VP9/WebM';
    setFailureReason(code === MediaError.MEDIA_ERR_DECODE || code === MediaError.MEDIA_ERR_SRC_NOT_SUPPORTED
      ? 'This browser could not decode the ' + format + ' clip.'
      : code === MediaError.MEDIA_ERR_NETWORK
        ? 'The clip could not load from the server. Check the connection and retry.'
        : 'The clip could not play. Retry it, or report the playback problem.');
    setFailed(true);
    setWatched(false);
    setPlaying(false);
  }

  async function toggleClip() {
    const media = clip.current;
    if (!media) return;
    if (playing) {
      media.pause();
      return;
    }
    if (failed) {
      setFailed(false);
      setFailureReason('');
      setWatched(false);
      media.pause();
      media.currentTime = 0;
      media.load();
    }
    if (media.ended) media.currentTime = 0;
    setWatched(false);
    await playClip(media);
  }

  async function playClip(media: HTMLVideoElement) {
    try {
      await media.play();
    } catch (failure) {
      if (!(failure instanceof DOMException && failure.name === 'AbortError')) reportPlaybackError();
    }
  }

  function switchToMp4() {
    flushSync(() => {
      onUseMp4();
      setFailed(false);
      setFailureReason('');
      setWatched(false);
      setPlaying(false);
    });
    if (clip.current) void playClip(clip.current);
  }

  return <div className="evaluation-trial">
    <section className="panel evaluation-player" aria-label="Stimulus">
      <video aria-label="Simulated NAO gesture" ref={clip} src={useMp4 ? trial.media + '?format=mp4' : trial.media} playsInline muted preload="metadata"
        onPlay={() => setPlaying(true)} onPause={() => setPlaying(false)}
        onEnded={() => { setWatched(true); setPlaying(false); }}
        onError={reportPlaybackError} />
      <div className="evaluation-player-actions">
        <button type="button" className="send" disabled={busy} onClick={() => void toggleClip()}>
          {playing ? 'Pause clip' : failed ? 'Retry clip' : watched ? 'Replay clip' : 'Play clip'}
        </button>
        {trial.mode === 'rehearsal' && !useMp4 && (failed || !supportsVp9) &&
          <button type="button" className="secondary" disabled={busy} onClick={switchToMp4}>Play MP4 version</button>}
        <button type="button" className="secondary" disabled={busy}
          onClick={() => onObserve({ playback_failed: true })}>Report playback problem</button>
      </div>
      {!supportsVp9 && !useMp4 && <p role="status">
        This browser may not support the VP9/WebM clip format. Try a current Chrome or Firefox browser.
      </p>}
      {failed && <p role="status">{failureReason || 'The clip could not play. Retry it or report the playback problem.'}</p>}
    </section>
    <form className="panel evaluation-answers" onSubmit={event => {
      event.preventDefault();
      if (watched && !busy && guess) onObserve({ answer: guess, ...(confidence ? { confidence: Number(confidence) } : {}) });
    }}>
      <fieldset disabled={!watched || busy}>
        <legend>What emotion did the robot express?</legend>
        <div className="evaluation-choices">{trial.choices.map(item =>
          <label key={item}><input type="radio" name="emotion" value={item} checked={guess === item}
            onChange={() => setGuess(item)} />{labels[item] ?? item}</label>)}</div>
        <label className="evaluation-confidence">Confidence (optional)
          <select value={confidence} onChange={event => setConfidence(event.target.value)}>
            <option value="">Choose if you want</option>
            {[1, 2, 3, 4, 5].map(level => <option key={level} value={level}>
              {level}{level === 1 ? ' · Low' : level === 5 ? ' · High' : ''}
            </option>)}
          </select>
        </label>
      </fieldset>
      <p className="evaluation-help">{watched ? 'You can select the same emotion on both clips.'
        : 'Play the full clip to enable the response.'}</p>
      <button type="submit" className="send" disabled={!watched || busy || !guess}>Save response</button>
    </form>
  </div>;
}

export function EmotionTrial({ id }: { id: string }) {
  const [trial, setTrial] = useState<TrialState>();
  const [busy, setBusy] = useState(false);
  const [mp4Run, setMp4Run] = useState('');
  const [error, setError] = useState('');
  const path = '/runs/' + encodeURIComponent(id);

  async function load(signal?: AbortSignal) {
    setError('');
    try {
      setTrial(await api<TrialState>(path, { signal }));
    } catch (failure) {
      if (!signal?.aborted) setError((failure as Error).message);
    }
  }

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [path]);

  async function observe(response: Observation) {
    if (!trial || trial.complete || busy) return;
    setBusy(true);
    setError('');
    try {
      setTrial(await api<TrialState>(path + '/responses', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ trial: trial.trial, stage: trial.stage, ...response }),
      }));
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <Frame>
    <div className="evaluation-heading">
      <div><h1>Emotion evaluation</h1>
        {trial?.participant_code && <p>{trial.participant_code}{trial.mode === 'rehearsal' && ' · Rehearsal'}</p>}
        {trial && !trial.complete && <p>Watch both silent clips and record how you interpret each movement.</p>}</div>
      {trial && !trial.complete && <div className="evaluation-progress" aria-live="polite">
        <strong>Trial {trial.trial} of {trial.total}</strong><span>Clip {trial.stage} of 2</span>
      </div>}
    </div>
    {error && <div className="evaluation-error" role="alert">{error}
      <button type="button" className="secondary" onClick={() => void load()}>Reload saved progress</button>
      {!trial && <a className="evaluation-open" href="/?evaluate=participant">Enter invitation</a>}
    </div>}
    {trial?.complete ? <section className="panel evaluation-message">
      <h2>Session complete</h2><p>Your responses have been saved.</p>
    </section> : trial ? <TrialStep key={trial.trial + '/' + trial.stage} trial={trial}
      useMp4={trial.mode === 'rehearsal' && mp4Run === id} onUseMp4={() => setMp4Run(id)}
      busy={busy} onObserve={response => void observe(response)} />
      : !error && <p role="status">Loading your trial…</p>}
  </Frame>;
}

function MeasurementTable({ values }: { values: Record<string, Counts> }) {
  return <table><thead><tr><th scope="col">Strategy</th><th scope="col">Initial misreadings</th>
    <th scope="col">Correct after repair</th></tr></thead>
    <tbody>{Object.entries(values).map(([name, count]) => <tr key={name}>
      <th scope="row">{name === 'fixed' ? 'Fixed alternate' : 'Confusion-aware'}</th>
      <td>{count.eligible}</td><td>{count.recovered} / {count.eligible}</td>
    </tr>)}</tbody></table>;
}

function Matrix({ values }: { values: Summary['confusion']['first'] }) {
  const targets = Object.keys(values);
  const responses = Object.keys(values[targets[0]] ?? {});
  return <table className="evaluation-matrix">
    <thead><tr><th scope="col">Intended</th>{responses.map(label =>
      <th key={label} scope="col">{labels[label]}</th>)}</tr></thead>
    <tbody>{targets.map(target => {
      const row = values[target];
      const total = Object.values(row).reduce((sum, count) => sum + count, 0);
      return <tr key={target}><th scope="row">{labels[target]}</th>
        {responses.map(label => <td key={label} style={total && row[label] ? {
          backgroundColor: 'rgba(77, 188, 162, ' + (0.12 + 0.26 * row[label] / total) + ')',
        } : undefined}>{row[label]}</td>)}</tr>;
    })}</tbody>
  </table>;
}

function Findings({ report }: { report: Report }) {
  const [stage, setStage] = useState<'first' | 'second'>('first');
  const summary = report.summary;
  function difference(value: number) {
    return (value * 100).toLocaleString(undefined, { signDisplay: 'exceptZero', maximumFractionDigits: 1 }) + ' pp';
  }
  return <>
    <div className="evaluation-metrics">
      <div><span>Completed runs</span><strong>{report.completed_runs} / {report.runs}</strong></div>
      <div><span>Paired repair difference</span><strong>{summary.paired_difference == null
        ? '—' : difference(summary.paired_difference)}</strong>
        <small>{summary.paired_runs} runs with eligible trials in both strategies</small></div>
      <div><span>Playback failures</span><strong>{summary.playback_failures}</strong></div>
    </div>
    <p className="evaluation-help">Repair recovery counts named first misreadings with a second response.
      {summary.paired_interval && ' Descriptive 95% bootstrap interval: '
        + summary.paired_interval.map(difference).join(' to ') + '.'}</p>
    <div className="evaluation-table"><MeasurementTable values={summary.strategies} /></div>
    {Object.keys(summary.views).length > 0 && <details className="evaluation-views">
      <summary>Compare camera views</summary>
      {Object.entries(summary.views).map(([view, metrics]) => <div key={view} className="evaluation-table">
        <h3>{view === 'front' ? 'Front' : view === 'three-quarter' ? 'Three-quarter' : view}</h3>
        <MeasurementTable values={metrics} />
      </div>)}
    </details>}
    <div className="evaluation-matrix-heading">
      <h3>Confusion matrix</h3>
      <select aria-label="Confusion matrix stage" value={stage} onChange={event => setStage(event.target.value as typeof stage)}>
        <option value="first">First guess</option><option value="second">Second guess</option>
      </select>
    </div>
    <div className="evaluation-table"><Matrix values={summary.confusion[stage]} /></div>
    {report.trials.length > 0 && <details className="evaluation-views">
      <summary>Recent trial decisions</summary>
      <div className="evaluation-table"><table>
        <thead><tr><th>Trial</th><th>Intended</th><th>First guess</th><th>Second clip</th><th>Second guess</th></tr></thead>
        <tbody>{report.trials.slice(-8).reverse().map(row => <tr key={row.run_id + '/' + row.trial}>
          <th scope="row">{row.participant_code ? `${row.participant_code} · ${row.trial}` : row.trial}</th><td>{labels[row.intended]}</td>
          <td>{row.first_answer ? labels[row.first_answer] : '—'}</td>
          <td>{row.failed_stage ? 'Playback problem' : row.decision === 'confusion_match' && row.first_answer
            ? 'Repair after ' + labels[row.first_answer] + ' guess' : row.decision ? 'Fixed alternate' : '—'}</td>
          <td>{row.second_answer ? labels[row.second_answer] : '—'}</td>
        </tr>)}</tbody>
      </table></div>
    </details>}
  </>;
}

function TimingPreview() {
  const [versions, setVersions] = useState<Timing['versions']>([]);
  const [selected, setSelected] = useState<'a' | 'b'>('a');
  const [error, setError] = useState('');
  async function load() {
    try {
      setVersions((await api<Timing>('/timing')).versions);
      setError('');
    } catch (failure) {
      setError((failure as Error).message);
    }
  }
  return <details className="panel evaluation-block" onToggle={event => {
    if (event.currentTarget.open && !versions.length) void load();
  }}>
    <summary>Speech timing preview</summary>
    <p className="evaluation-help">The NAO motion and spoken line are identical. These videos vary the speech start offset.</p>
    {error && <p role="alert">{error}</p>}
    <div className="evaluation-timing">
      <div className="evaluation-player-actions" role="group" aria-label="Speech onset">
        {versions.map(version => <button key={version.id} type="button" className="secondary"
          aria-pressed={selected === version.id} onClick={() => setSelected(version.id)}>
          {version.speech_offset_ms} ms offset
        </button>)}
      </div>
      {versions.length > 0 && <video key={selected} aria-label="Speech timing video" controls playsInline
        preload="metadata" src={endpoint + '/timing/' + selected} />}
    </div>
  </details>;
}

export function EvaluationResearch() {
  const [packs, setPacks] = useState<Partial<Record<Mode, PackStatus>>>({});
  const [mode, setMode] = useState<Mode>('rehearsal');
  const [key, setKey] = useState('');
  const [report, setReport] = useState<Report>();
  const [rehearsalLink, setRehearsalLink] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [roster, setRoster] = useState<Roster>();
  const [selectedCode, setSelectedCode] = useState('P01');
  const [consentConfirmed, setConsentConfirmed] = useState(false);
  const [issued, setIssued] = useState<{ code: string; invitation: string }>();
  const [rosterResults, setRosterResults] = useState(false);
  const headers = key ? { 'X-Emora-Study-Key': key } : undefined;
  const pack = packs[mode];
  const selected = roster?.participants.find(item => item.code === selectedCode);
  const researchPath = '/research?mode=' + mode + '&roster=' + rosterResults;
  const participantLink = issued ? '/?evaluate=participant#' + new URLSearchParams({
    mode, code: issued.code, invite: issued.invitation,
  }) : '';

  useEffect(() => {
    const abort = new AbortController();
    void api<typeof packs>('/status', { signal: abort.signal }).then(setPacks).catch(failure => {
      if (!abort.signal.aborted) setError(failure.message);
    });
    return () => abort.abort();
  }, []);

  async function run(operation: () => Promise<void>) {
    if (busy) return;
    setBusy(true);
    setError('');
    try {
      await operation();
    } catch (failure) {
      setError((failure as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function exportReport(format: 'csv' | 'json') {
    const response = await fetch(endpoint + researchPath + '&format=' + format,
      { headers, cache: 'no-store' });
    if (!response.ok) throw new Error('The research export is unavailable. Check your operator access.');
    const url = URL.createObjectURL(await response.blob());
    const link = document.createElement('a');
    link.href = url;
    link.download = 'emora-evaluation-' + mode + (rosterResults ? '-participants' : '') + '.' + format;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  async function refreshRoster() {
    setRoster(await api<Roster>('/participants?mode=' + mode, { headers }));
  }

  function resetRoster() {
    setRoster(undefined);
    setIssued(undefined);
    setConsentConfirmed(false);
  }

  return <Frame researcher>
    <div className="evaluation-heading"><div><h1>Emotion Evaluation Studio</h1>
      <p>Compare a fixed alternate with a gesture selected from the viewer’s first interpretation.</p></div></div>
    {error && <p className="evaluation-error" role="alert">{error}</p>}
    <section className="panel evaluation-block" aria-labelledby="evaluation-run-heading">
      <h2 id="evaluation-run-heading">Run evaluation</h2>
      {packs.study && <label>Data mode <select value={mode} disabled={busy} onChange={event => {
        const next = event.target.value as Mode;
        setMode(next); setReport(undefined); setRehearsalLink(''); setError(''); resetRoster();
        setRosterResults(next === 'study' && !!packs.study?.roster_available);
      }}><option value="rehearsal">Rehearsal</option><option value="study">Approved study</option></select></label>}
      {(mode === 'study' || pack?.roster_available) && <label>Study operator key
        <input type="password" autoComplete="off" disabled={busy} value={key} onChange={event => {
          setKey(event.target.value); setReport(undefined); resetRoster();
        }} />
      </label>}
      {mode === 'rehearsal' && <p>Rehearsal only. The bundled repair choices are illustrative.</p>}
      {pack && <p className="evaluation-help">{pack.version} · {pack.trials} trials · two silent clips per trial</p>}
      <div className="evaluation-player-actions">
        {(mode === 'rehearsal' || !pack?.roster_available) && <button type="button" className="send" disabled={!pack || busy || (mode === 'study' && !key)}
          onClick={() => void run(async () => {
            const created = await api<TrialState>('/runs?mode=' + mode, { method: 'POST', headers });
            setRehearsalLink('/?evaluate=' + created.id);
          })}>Start {mode === 'study' ? 'study run' : 'rehearsal'}</button>}
        {rehearsalLink && <a className="evaluation-open" href={rehearsalLink} target="_blank" rel="noopener">
          Open participant view <span aria-hidden="true">↗</span>
        </a>}
      </div>
    </section>
    {pack?.roster_available && <section className="panel evaluation-block" aria-labelledby="evaluation-roster-heading">
      <div className="evaluation-matrix-heading"><h2 id="evaluation-roster-heading">Participant roster</h2>
        <button type="button" className="secondary" disabled={busy || !key}
          onClick={() => void run(refreshRoster)}>Refresh roster</button>
      </div>
      {mode === 'rehearsal' && <p className="evaluation-help">Use synthetic responses for this roster rehearsal.</p>}
      {roster && <>
        <div className="evaluation-table"><table><thead><tr><th scope="col">Code</th><th scope="col">Status</th>
          <th scope="col">Trials recorded</th></tr></thead><tbody>{roster.participants.map(item =>
          <tr key={item.code}><th scope="row">{item.code}</th><td>{participantStatus[item.status]}</td>
            <td>{item.completed_trials} / {roster.total_trials}</td></tr>)}</tbody></table></div>
        <label>Participant to manage <select value={selectedCode} disabled={busy} onChange={event => {
          setSelectedCode(event.target.value); setConsentConfirmed(false); setIssued(undefined);
        }}>{roster.participants.map(item => <option key={item.code}>{item.code}</option>)}</select></label>
        {mode === 'study' && <label><input type="checkbox" checked={consentConfirmed} disabled={busy}
          onChange={event => setConsentConfirmed(event.target.checked)} />Approved consent is recorded for {selectedCode}.</label>}
        <div className="evaluation-player-actions">
          <button type="button" className="send" disabled={busy || selected?.status === 'withdrawn' || (mode === 'study' && !consentConfirmed)}
            onClick={() => {
              if (selected?.status !== 'uninvited' && !window.confirm(`Replace ${selectedCode}'s invitation? Its saved progress will remain available through the new link.`)) return;
              void run(async () => {
                setIssued(await api<{ code: string; invitation: string }>('/participants/' + selectedCode + '/invitation?mode=' + mode, {
                  method: 'POST', headers: { ...headers, 'Content-Type': 'application/json' },
                  body: JSON.stringify({ consent_confirmed: consentConfirmed }),
                }));
                setConsentConfirmed(false);
                await refreshRoster();
              });
            }}>{selected?.status === 'uninvited' ? 'Create invitation' : 'Replace invitation'}</button>
          <button type="button" className="secondary" disabled={busy || selected?.status === 'uninvited' || selected?.status === 'withdrawn'}
            onClick={() => {
              if (!window.confirm(`Withdraw ${selectedCode}? Access will close and this session will be excluded from research exports.`)) return;
              void run(async () => {
                const result = await fetch(endpoint + '/participants/' + selectedCode + '/withdraw?mode=' + mode, {
                  method: 'POST', headers,
                });
                if (!result.ok) throw new Error('Could not withdraw this participant. Refresh the roster and try again.');
                setIssued(undefined);
                setConsentConfirmed(false);
                setReport(undefined);
                await refreshRoster();
              });
            }}>Withdraw participant</button>
        </div>
        {issued && <div className="evaluation-invitation">
          <label>Private invitation link for {issued.code}
            <input type="text" readOnly value={new URL(participantLink, location.origin).href} onFocus={event => event.target.select()} />
          </label>
          <label>Invitation code <input type="text" readOnly value={issued.invitation} onFocus={event => event.target.select()} /></label>
          <a className="evaluation-open" href={participantLink} target="_blank" rel="noreferrer">Open participant task</a>
        </div>}
      </>}
    </section>}
    <section className="panel evaluation-block" aria-labelledby="evaluation-results-heading">
      <div className="evaluation-matrix-heading"><h2 id="evaluation-results-heading">Research results</h2>
        <div className="evaluation-player-actions">
          <button type="button" className="secondary" disabled={!pack || busy}
            onClick={() => void run(async () => setReport(await api<Report>(researchPath, { headers })))}>
            Refresh results
          </button>
          <button type="button" className="secondary" disabled={!pack || busy}
            onClick={() => void run(() => exportReport('csv'))}>Export CSV</button>
          <button type="button" className="secondary" disabled={!pack || busy}
            onClick={() => void run(() => exportReport('json'))}>Export JSON</button>
        </div>
      </div>
      {pack?.roster_available && <label>Results source <select value={rosterResults ? 'roster' : 'legacy'} disabled={busy}
        onChange={event => { setRosterResults(event.target.value === 'roster'); setReport(undefined); }}>
        <option value="roster">Participant roster</option><option value="legacy">Direct runs</option>
      </select></label>}
      {report ? <Findings report={report} /> : <p className="evaluation-help">Refresh results to load saved trials for this mode.</p>}
    </section>
    <TimingPreview />
  </Frame>;
}
