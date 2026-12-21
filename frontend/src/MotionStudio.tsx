import { clipExpressions, expressionLabels, reviewExpressionClip, saveExpressionAssignments,
  type ClipExpression, type ExpressionAssignments } from './expressionClips';
import { useEffect, useRef, useState } from 'react';
import { useMicrophone } from './useMicrophone';
import type { useWebotsMotion } from './VirtualNao';
import type { BalanceReading, JointReading, JointSnapshot, PoseAxes, PoseProgram, WebotsJob } from './webots';

type SavedPose = PoseProgram & { name: string };
export type JointSelection = { name: string; source: "editor" | "viewport" };
const savedKey = 'emora-motion-studio-v1';
const radiansToDegrees = 180 / Math.PI;
const commandExamples = ['Turn your head left', 'Raise your right hand', 'Bend your left knee a little'];

const jointGroups = [
  { prefix: 'Head', label: 'Head' },
  { prefix: 'L', label: 'Left arm' },
  { prefix: 'R', label: 'Right arm' },
  { prefix: 'Leg', label: 'Legs' },
] as const;

const armLabels: Record<string, string> = {
  ShoulderPitch: 'Shoulder pitch',
  ShoulderRoll: 'Shoulder roll',
  ElbowYaw: 'Elbow rotation',
  ElbowRoll: 'Elbow bend',
  WristYaw: 'Wrist turn',
  HandGrip: 'Hand grip',
};

const legLabels: Record<string, string> = {
  LegHipPitch: 'Hip pitch',
  LegKneePitch: 'Knee bend',
  LegAnklePitch: 'Ankle pitch',
};

function normalizeName(name: string) {
  return name.normalize('NFKC').trim().replace(/[.!?]+$/, '').trim().toLocaleLowerCase('en').replace(/\s+/g, ' ');
}

function replayName(text: string) {
  const match = /^(?:please )?play(?: (.*))?$/.exec(normalizeName(text));
  return match ? (match[1] ?? '').replace(/^my(?: |$)/, '') : null;
}

function usesLegs(frames: PoseProgram['frames']) {
  return frames.some(frame => Object.keys(frame).some(axis => axis in legLabels));
}

function groupFor(axis: string) {
  if (axis in legLabels) return 'Leg';
  return jointGroups.find(group => axis.startsWith(group.prefix))?.prefix;
}


function degrees(angle: number | null) {
  return angle === null ? '—' : (angle * radiansToDegrees).toFixed(1) + '°';
}

function loadPoses(): SavedPose[] {
  try {
    const saved: SavedPose[] = JSON.parse(localStorage.getItem(savedKey) ?? '[]');
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

function SpeakerCamera() {
  const [enabled, setEnabled] = useState(false);
  const [error, setError] = useState('');
  const video = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (!enabled) return;
    let stream: MediaStream | undefined;
    let released = false;
    async function open() {
      try {
        stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 480 } }, audio: false });
        if (released) stream.getTracks().forEach(track => track.stop());
        else if (video.current) video.current.srcObject = stream;
      } catch {
        if (!released) {
          setError('Webcam unavailable. Allow camera access or continue with voice.');
          setEnabled(false);
        }
      }
    }
    void open();
    return () => {
      released = true;
      stream?.getTracks().forEach(track => track.stop());
    };
  }, [enabled]);

  return <div className="speaker-camera">
    <button className="secondary" type="button" aria-pressed={enabled}
      disabled={!navigator.mediaDevices?.getUserMedia}
      onClick={() => { setError(''); setEnabled(!enabled); }}>
      {enabled ? 'Turn off my camera' : 'Show my camera'}
    </button>
    {enabled && <video ref={video} autoPlay playsInline muted aria-label="Local webcam preview" />}
    {error && <p role="alert" className="error">{error}</p>}
  </div>;
}

export function MotionStudio({ simulation, connected, selection, onSelect, assignments, onAssignmentsChange }: {
  simulation: ReturnType<typeof useWebotsMotion>;
  connected: boolean;
  selection: JointSelection;
  onSelect: (selection: JointSelection) => void;
  assignments: ExpressionAssignments;
  onAssignmentsChange: (assignments: ExpressionAssignments) => void;
}) {
  const [axes, setAxes] = useState<PoseAxes>({});
  const [joints, setJoints] = useState<JointReading[]>([]);
  const [balance, setBalance] = useState<BalanceReading | null>(null);
  const { name } = selection;
  const selectJoint = (name: string) => onSelect({ name, source: 'editor' });
  const [jointGroup, setJointGroup] = useState<typeof jointGroups[number]['prefix']>('Head');
  const [readingsReady, setReadingsReady] = useState(false);
  const [tool, setTool] = useState<'pose' | 'voice'>('pose');
  const [frames, setFrames] = useState<PoseProgram['frames']>([{}]);
  const [index, setIndex] = useState(0);
  const [duration, setDuration] = useState(1600);
  const [saved, setSaved] = useState(loadPoses);
  const [saveName, setSaveName] = useState('');
  const [saveStatus, setSaveStatus] = useState('');
  const [expression, setExpression] = useState<ClipExpression>('joy');
  const [reviewed, setReviewed] = useState<{ id: string; signature: string }>();
  const [assignmentPending, setAssignmentPending] = useState(false);
  const [assignmentStatus, setAssignmentStatus] = useState('');
  const [command, setCommand] = useState('');
  const [pendingClip, setPendingClip] = useState<SavedPose>();
  const [autoRun, setAutoRun] = useState(false);
  const autoRunRef = useRef(false);
  const isConnected = useRef(connected);
  isConnected.current = connected;
  const [result, setResult] = useState('');
  const [requestPending, setRequestPending] = useState(false);
  const acting = useRef(false);
  const blocked = simulation.running || requestPending || assignmentPending || !connected;
  const microphone = useMicrophone(({ text }) => {
    changeCommand(text);
    if (isConnected.current && text.trim() && (replayName(text) !== null || autoRunRef.current)) {
      void sendCommand(text);
    }
  }, 9000);

  useEffect(() => {
    if (!connected) {
      setReadingsReady(false);
      setBalance(null);
      return;
    }
    const abort = new AbortController();
    let timer: number | undefined;
    async function poll() {
      try {
        const response = await fetch('/api/simulator/joints', {
          signal: AbortSignal.any([abort.signal, AbortSignal.timeout(1600)]), cache: 'no-store',
        });
        if (!response.ok) throw new Error();
        const snapshot: JointSnapshot = await response.json();
        if (!abort.signal.aborted) {
          setJoints(snapshot.joints);
          setBalance(snapshot.balance ?? null);
          setReadingsReady(true);
        }
      } catch {
        if (!abort.signal.aborted) {
          setReadingsReady(false);
          setBalance(null);
        }
      } finally {
        if (!abort.signal.aborted) timer = window.setTimeout(poll, 300);
      }
    }
    async function loadAxes() {
      try {
        const response = await fetch('/api/simulator/pose-axes', { signal: abort.signal });
        if (response.ok && !abort.signal.aborted) setAxes(await response.json());
      } catch {
        if (!abort.signal.aborted) setAxes({});
      }
    }
    void loadAxes();
    void poll();
    return () => {
      abort.abort();
      window.clearTimeout(timer);
    };
  }, [connected]);

  const linkedAxis = 'Leg' + name.slice(1);
  const editingAxis = linkedAxis in legLabels ? linkedAxis : name;
  useEffect(() => {
    if (selection.source !== 'viewport') return;
    if (microphone.busy) microphone.cancel();
    setPendingClip(undefined);
    const group = groupFor(editingAxis);
    if (group) setJointGroup(group);
    setTool('pose');
  }, [selection, editingAxis]);

  const selected = joints.find(joint => joint.name === name);
  const minimumDuration = Math.max(1400, 500 * (frames.length + 1));
  const validDuration = duration >= minimumDuration && duration <= 5000;
  const frame = frames[index];
  const kneeBend = frame.LegKneePitch ?? 0;
  const needsSupport = usesLegs(frames) && !balance?.stable;

  function replaceFrame(pose: PoseProgram['frames'][number]) {
    setFrames(previous => previous.map((frame, position) => position === index ? pose : frame));
  }

  function adjust(axis: string, value: number) {
    if (!(axis in legLabels)) {
      replaceFrame({ ...frame, [axis]: value });
      return;
    }
    const knee = axis === 'LegKneePitch' ? value : kneeBend;
    const hip = axis === 'LegHipPitch' ? value : axis === 'LegAnklePitch' ? -knee - value : -knee / 2;
    replaceFrame({ ...frame, LegKneePitch: knee, LegHipPitch: Number(hip.toFixed(3)),
      LegAnklePitch: Number((-knee - hip).toFixed(3)) });
  }

  function mirror() {
    const source = frames[index];
    const pose: PoseProgram['frames'][number] = {};
    for (const [axis, angle] of Object.entries(source)) {
      const group = groupFor(axis);
      const opposite = group === 'L' ? 'R' + axis.slice(1) : group === 'R' ? 'L' + axis.slice(1) : axis;
      pose[opposite] = axis.endsWith('Roll') || axis.endsWith('Yaw') ? -angle : angle;
    }
    replaceFrame(pose);
  }

  function addFrame() {
    setFrames([...frames, { ...frames[index] }]);
    setIndex(frames.length);
    setDuration(Math.max(duration, 500 * (frames.length + 2)));
  }

  function removeFrame() {
    setFrames(frames.filter((_, position) => position !== index));
    setIndex(Math.max(0, index - 1));
  }

  function save() {
    const label = saveName.trim();
    const key = normalizeName(label);
    if (!key || !validDuration) return;
    const updated = [{ name: label, frames, duration_ms: duration },
      ...saved.filter(clip => normalizeName(clip.name) !== key)].slice(0, 20);
    try {
      localStorage.setItem(savedKey, JSON.stringify(updated));
      setSaved(updated);
      setSaveStatus('Saved in this browser.');
    } catch {
      setSaveStatus('The browser could not save this clip.');
    }
  }

  function load(label: string) {
    const clip = saved.find(entry => entry.name === label);
    if (!clip) return;
    setFrames(clip.frames);
    setDuration(clip.duration_ms);
    setIndex(0);
    setSaveName(clip.name);
    setSaveStatus('');
  }

  const program: PoseProgram = { duration_ms: duration, frames };
  const signature = JSON.stringify(program);
  const readyToAssign = Boolean(reviewed?.signature === signature && saved.some(clip =>
    clip.name === saveName.trim() && JSON.stringify({ duration_ms: clip.duration_ms, frames: clip.frames }) === signature));

  async function preview() {
    setReviewed(undefined);
    setAssignmentStatus('');
    try {
      const job = await simulation.pose(program);
      if (job.state === 'completed') setReviewed({ id: job.id, signature });
    } catch {
      // The simulator panel shows playback errors.
    }
  }

  async function assignClip() {
    if (!reviewed || !readyToAssign || blocked) return;
    setAssignmentPending(true);
    setAssignmentStatus('');
    try {
      const clip = await reviewExpressionClip(reviewed.id, expression, saveName.trim());
      const updated = { ...assignments, [expression]: clip };
      saveExpressionAssignments(updated);
      onAssignmentsChange(updated);
      setAssignmentStatus(clip.name + ' assigned to ' + expressionLabels[expression] + '.');
    } catch (failure) {
      setAssignmentStatus(failure instanceof Error ? failure.message : 'Could not assign this clip.');
    } finally {
      setAssignmentPending(false);
    }
  }

  function removeAssignment(expression: ClipExpression) {
    const updated = { ...assignments };
    delete updated[expression];
    try {
      saveExpressionAssignments(updated);
      onAssignmentsChange(updated);
      setAssignmentStatus(expressionLabels[expression] + ' clip removed.');
    } catch {
      setAssignmentStatus('The browser could not remove this assignment.');
    }
  }

  function changeCommand(value: string) {
    setCommand(value);
    setPendingClip(undefined);
    setResult('');
  }

  async function runMotion(start: () => Promise<WebotsJob>, label?: string) {
    if (acting.current || !isConnected.current) return;
    acting.current = true;
    setRequestPending(true);
    setResult('');
    try {
      const job = await start();
      const completed = label ? label + ' replayed' : (job.gesture_id ?? 'Motion').replaceAll('_', ' ').toLowerCase();
      setResult(job.state === 'cancelled' ? 'Motion stopped · Webots confirmed'
        : completed + ' · Webots confirmed');
    } catch (failure) {
      setResult(failure instanceof Error ? failure.message : 'Could not run the motion command.');
    } finally {
      acting.current = false;
      setRequestPending(false);
    }
  }

  async function sendCommand(phrase: string) {
    const requested = replayName(phrase);
    if (requested === null) {
      await runMotion(() => simulation.command(phrase.trim()));
      return;
    }
    const matches = saved.filter(clip => normalizeName(clip.name) === requested);
    setPendingClip(matches.length === 1 ? matches[0] : undefined);
    setResult(matches.length === 1 ? '' : matches.length > 1
      ? 'More than one clip matches. Give them distinct names in Pose timeline.'
      : 'Say “play” followed by the name of a clip saved in this browser.');
  }

  return <section className="panel motion-studio" aria-labelledby="motion-heading">
    <div className="panel-header">
      <div><h2 id="motion-heading">Motion Studio</h2><p>NAO V5 · Webots</p></div>
      <span className={readingsReady ? 'joint-live' : 'joint-live joint-live--waiting'}>
        {readingsReady ? joints.length + ' actuators online' : 'Waiting for joint readings'}
      </span>
    </div>
    <div className="joint-inspector">
      <label htmlFor="inspect-joint">Inspect a joint</label>
      <select id="inspect-joint" value={name} onChange={event => {
        const joint = event.target.value;
        selectJoint(joint);
        const group = groupFor(joint);
        if (('Leg' + joint.slice(1)) in axes) setJointGroup('Leg');
        else if (group && joint in axes) setJointGroup(group);
      }}>
        {!selected && <option value={name}>{name}</option>}
        {joints.map(joint => <option key={joint.name} value={joint.name}>{joint.name}</option>)}
      </select>
      {selected && <dl className="joint-values">
        <div><dt>Measured</dt><dd>{degrees(selected.position)}</dd></div>
        <div><dt>Target</dt><dd>{degrees(selected.target)}</dd></div>
        <div><dt>Travel limits</dt><dd>{degrees(selected.minimum)} to {degrees(selected.maximum)}</dd></div>
      </dl>}
    </div>
    <div className="motion-tabs" role="group" aria-label="Motion tools">
      <button type="button" className="secondary" aria-pressed={tool === 'pose'} disabled={microphone.busy}
        onClick={() => setTool('pose')}>Pose timeline</button>
      <button type="button" className="secondary" aria-pressed={tool === 'voice'}
        onClick={() => setTool('voice')}>Voice commands</button>
    </div>
    {tool === 'pose' ? <div className="pose-editor">
      <div className="keyframe-row" role="group" aria-label="Pose keyframes">
        <span>Rest</span>
        {frames.map((_, frame) => <button key={frame} type="button" className="secondary" aria-pressed={index === frame}
          onClick={() => setIndex(frame)}>Pose {frame + 1}</button>)}
        <span>Rest</span>
        <button type="button" className="secondary" disabled={frames.length >= 4} onClick={addFrame}>Add pose</button>
        <button type="button" className="secondary" onClick={mirror}>Mirror pose</button>
        <button type="button" className="secondary" onClick={() => replaceFrame({})}>Reset pose</button>
        {frames.length > 1 && <button type="button" className="secondary" onClick={removeFrame}>Remove pose</button>}
      </div>
      <div className="pose-groups" role="group" aria-label="Pose joint group">
        {jointGroups.filter(({ prefix }) => prefix !== 'Leg' || 'LegKneePitch' in axes).map(({ prefix, label }) => <button key={prefix} className="secondary" type="button"
          aria-pressed={jointGroup === prefix} onClick={() => setJointGroup(prefix)}>{label}</button>)}
      </div>
      {jointGroup === 'Leg' && <div className="leg-balance">
        <p>Set the knee bend first. Hip and ankle adjustments keep both feet level.</p>
        <dl className="joint-values">
          <div><dt>Torso tilt</dt><dd>{balance?.roll == null || balance.pitch == null
            ? '—' : degrees(Math.hypot(balance.roll, balance.pitch))}</dd></div>
          <div><dt>Left / right foot</dt><dd>{balance?.left_force == null || balance.right_force == null
            ? '—' : balance.left_force.toFixed(1) + ' / ' + balance.right_force.toFixed(1) + ' N'}</dd></div>
        </dl>
        <p role="status" aria-label="Leg balance">{balance?.stable ? 'Both feet supported'
          : balance ? 'Waiting for stable footing' : 'Waiting for balance sensors'}</p>
      </div>}
      <div className="pose-sliders">
        {Object.entries(axes).filter(([axis]) => groupFor(axis) === jointGroup).map(([axis, [min, max]]) => {
          const value = frame[axis] ?? 0;
          const grip = axis.endsWith('HandGrip');
          const linked = axis === 'LegHipPitch' || axis === 'LegAnklePitch';
          const lower = linked ? Number(Math.max(min, -kneeBend, -kneeBend / 2 - 0.025).toFixed(3)) : min;
          const upper = linked ? Number(Math.min(max, -kneeBend / 2 + 0.025).toFixed(3)) : max;
          return <label key={axis} data-selected={axis === editingAxis}>
            <span>{legLabels[axis] ?? armLabels[axis.slice(1)] ?? axis}</span>
            <input type="range" min={lower} max={upper} step={linked ? '0.005' : axis === 'LegKneePitch' ? '0.02' : '0.01'} value={value}
              aria-label={axis + ' offset'} disabled={linked && !kneeBend}
              onFocus={() => {
                if (!grip && axis !== editingAxis) selectJoint(axis in legLabels ? 'L' + axis.slice(3) : axis);
              }}
              onChange={event => adjust(axis, event.currentTarget.valueAsNumber)} />
            <output>{grip ? Math.round(100 * value / max) + '%' : degrees(value)}</output>
          </label>;
        })}
      </div>
      <div className="motion-actions">
        <label>Duration <input type="number" min={minimumDuration} max={5000} step={100} value={duration}
          aria-label="Duration in milliseconds" onChange={event => setDuration(Number(event.target.value))} /> ms</label>
        <button type="button" className="send" disabled={blocked || !validDuration || needsSupport}
          onClick={() => void preview()}>Preview in Webots</button>
      </div>
      {needsSupport && <p>Leg previews require balance sensors and support under both feet.</p>}
      <form className="motion-save" onSubmit={event => { event.preventDefault(); save(); }}>
        <input aria-label="Clip name" placeholder="Name this clip" value={saveName} maxLength={48}
          onChange={event => setSaveName(event.target.value)} />
        <button type="submit" className="secondary" disabled={!normalizeName(saveName) || !validDuration}>Save clip</button>
        {saved.length > 0 && <select aria-label="Load saved clip" value="" onChange={event => load(event.target.value)}>
          <option value="">Load clip</option>
          {saved.map(clip => <option key={clip.name} value={clip.name}>{clip.name}</option>)}
        </select>}
      </form>
      {saveStatus && <p role="status">{saveStatus}</p>}
      <fieldset className="expression-clips">
        <legend>Live Condition C clips</legend>
        <p>Save a clip and complete its Webots preview before assigning it.</p>
        <div className="motion-actions">
          <label>Expression <select value={expression} disabled={assignmentPending}
            onChange={event => setExpression(event.target.value as ClipExpression)}>
            {clipExpressions.map(value => <option value={value} key={value}>{expressionLabels[value]}</option>)}
          </select></label>
          <button type="button" className="secondary" disabled={!readyToAssign || blocked}
            onClick={() => void assignClip()}>Assign clip</button>
        </div>
        {clipExpressions.map(value => assignments[value] && <div key={value} className="motion-actions">
          <span>{expressionLabels[value]} · <strong>{assignments[value].name}</strong></span>
          <button type="button" className="secondary" disabled={assignmentPending}
            onClick={() => removeAssignment(value)}>Remove {expressionLabels[value]} clip</button>
        </div>)}
        {assignmentStatus && <p role="status">{assignmentStatus}</p>}
      </fieldset>
    </div> : <div className="voice-motion">
      <form onSubmit={event => { event.preventDefault(); void sendCommand(command); }}>
        <input aria-label="Motion command" maxLength={160} value={command} placeholder="Turn your head left"
          onChange={event => changeCommand(event.target.value)} />
        <button type="submit" className="send" disabled={blocked || microphone.busy || !command.trim()}>
          {replayName(command) === null ? 'Move NAO' : 'Review clip'}
        </button>
      </form>
      <div className="examples">{commandExamples.map(example => <button key={example} type="button"
        onClick={() => changeCommand(example)}>{example}</button>)}
        {saved[0] && <button type="button" onClick={() => changeCommand('Play my ' + saved[0].name)}>
          Play my {saved[0].name}
        </button>}
      </div>
      {pendingClip && <div className="clip-confirm" role="group" aria-label="Confirm saved clip">
        <div><strong>{pendingClip.name}</strong><p>{pendingClip.frames.length} {pendingClip.frames.length === 1 ? 'keyframe' : 'keyframes'} · {pendingClip.duration_ms / 1000} s</p></div>
        <button className="send" type="button" disabled={blocked || microphone.busy || (usesLegs(pendingClip.frames) && !balance?.stable)}
          onClick={() => {
            const { name: clipName, duration_ms, frames: clipFrames } = pendingClip;
            setPendingClip(undefined);
            void runMotion(() => simulation.pose({ duration_ms, frames: clipFrames }), clipName);
          }}>Confirm playback</button>
        <button className="secondary" type="button" onClick={() => setPendingClip(undefined)}>Cancel replay</button>
        {usesLegs(pendingClip.frames) && !balance?.stable && <p>Wait for support under both feet.</p>}
      </div>}
      <div className="motion-actions">
        <button type="button" className="secondary" disabled={!microphone.supported || blocked || (microphone.busy && microphone.status !== 'recording')}
          onClick={() => { if (microphone.status === 'recording') microphone.stop();
            else { setPendingClip(undefined); setResult(''); void microphone.start(); } }}>
          {microphone.status === 'recording' ? 'Transcribe command' : 'Record command'}
        </button>
        <label><input type="checkbox" checked={autoRun} disabled={microphone.busy} onChange={event => {
          autoRunRef.current = event.target.checked;
          setAutoRun(event.target.checked);
        }} /> Run recognized commands</label>
        <span role="status" aria-label="Command microphone">{microphone.status}</span>
      </div>
      {microphone.error && <p className="error" role="alert">{microphone.error}</p>}
      {result && <p role="status" aria-label="Command result">{result}</p>}
      <SpeakerCamera />
    </div>}
  </section>;
}
