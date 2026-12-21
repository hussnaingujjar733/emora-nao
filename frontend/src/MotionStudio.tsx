import { useEffect, useRef, useState } from 'react';
import { useMicrophone } from './useMicrophone';
import type { useWebotsMotion } from './VirtualNao';
import type { JointReading, PoseAxes, PoseProgram } from './webots';

type SavedPose = PoseProgram & { name: string };
const savedKey = 'emora-motion-studio-v1';
const radiansToDegrees = 180 / Math.PI;
const commandExamples = ['Turn your head left', 'Raise your right hand', 'Bend your left knee a little'];

const jointGroups = [
  { prefix: 'Head', label: 'Head' },
  { prefix: 'L', label: 'Left arm' },
  { prefix: 'R', label: 'Right arm' },
] as const;

const armLabels: Record<string, string> = {
  ShoulderPitch: 'Shoulder pitch',
  ShoulderRoll: 'Shoulder roll',
  ElbowYaw: 'Elbow rotation',
  ElbowRoll: 'Elbow bend',
  WristYaw: 'Wrist turn',
  HandGrip: 'Hand grip',
};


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

export function MotionStudio({ simulation, connected }: {
  simulation: ReturnType<typeof useWebotsMotion>;
  connected: boolean;
}) {
  const [axes, setAxes] = useState<PoseAxes>({});
  const [joints, setJoints] = useState<JointReading[]>([]);
  const [name, setName] = useState('HeadYaw');
  const [jointGroup, setJointGroup] = useState<typeof jointGroups[number]['prefix']>('Head');
  const [readingsReady, setReadingsReady] = useState(false);
  const [tool, setTool] = useState<'pose' | 'voice'>('pose');
  const [frames, setFrames] = useState<PoseProgram['frames']>([{}]);
  const [index, setIndex] = useState(0);
  const [duration, setDuration] = useState(1600);
  const [saved, setSaved] = useState(loadPoses);
  const [saveName, setSaveName] = useState('');
  const [saveStatus, setSaveStatus] = useState('');
  const [command, setCommand] = useState('');
  const [autoRun, setAutoRun] = useState(false);
  const autoRunRef = useRef(false);
  const isConnected = useRef(connected);
  isConnected.current = connected;
  const [result, setResult] = useState('');
  const [requestPending, setRequestPending] = useState(false);
  const acting = useRef(false);
  const blocked = simulation.running || requestPending || !connected;
  const microphone = useMicrophone(({ text }) => {
    setCommand(text);
    if (autoRunRef.current && isConnected.current && text.trim()) void sendCommand(text);
  }, 9000);

  useEffect(() => {
    if (!connected) {
      setReadingsReady(false);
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
        const { joints: readings } = await response.json() as { joints: JointReading[] };
        if (!abort.signal.aborted) {
          setJoints(readings);
          setReadingsReady(true);
        }
      } catch {
        if (!abort.signal.aborted) setReadingsReady(false);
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

  const selected = joints.find(joint => joint.name === name);
  const minimumDuration = Math.max(1400, 500 * (frames.length + 1));
  const validDuration = duration >= minimumDuration && duration <= 5000;

  function replaceFrame(pose: PoseProgram['frames'][number]) {
    setFrames(previous => previous.map((frame, position) => position === index ? pose : frame));
  }

  function adjust(axis: string, value: number) {
    replaceFrame({ ...frames[index], [axis]: value });
  }

  function mirror() {
    const source = frames[index];
    const pose: PoseProgram['frames'][number] = {};
    for (const [axis, angle] of Object.entries(source)) {
      const opposite = axis.startsWith('L') ? 'R' + axis.slice(1) : axis.startsWith('R') ? 'L' + axis.slice(1) : axis;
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
    if (!label || !validDuration) return;
    const updated = [{ name: label, frames, duration_ms: duration }, ...saved.filter(clip => clip.name !== label)].slice(0, 20);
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

  async function sendCommand(phrase: string) {
    if (acting.current || !isConnected.current) return;
    acting.current = true;
    setRequestPending(true);
    setResult('');
    try {
      const job = await simulation.command(phrase.trim());
      setResult(job.state === 'cancelled' ? 'Motion stopped · Webots confirmed'
        : (job.gesture_id ?? 'Motion').replaceAll('_', ' ').toLowerCase() + ' · Webots confirmed');
    } catch (failure) {
      setResult(failure instanceof Error ? failure.message : 'Could not run the motion command.');
    } finally {
      acting.current = false;
      setRequestPending(false);
    }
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
        setName(joint);
        const group = jointGroups.find(item => joint.startsWith(item.prefix));
        if (group && joint in axes) setJointGroup(group.prefix);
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
        {jointGroups.map(({ prefix, label }) => <button key={prefix} className="secondary" type="button"
          aria-pressed={jointGroup === prefix} onClick={() => setJointGroup(prefix)}>{label}</button>)}
      </div>
      <div className="pose-sliders">
        {Object.entries(axes).filter(([axis]) => axis.startsWith(jointGroup)).map(([axis, [min, max]]) => {
          const value = frames[index][axis] ?? 0;
          const grip = axis.endsWith('HandGrip');
          return <label key={axis}>
            <span>{armLabels[axis.slice(1)] ?? axis}</span>
            <input type="range" min={min} max={max} step="0.01" value={value}
              aria-label={axis + ' offset'} onFocus={() => { if (!grip) setName(axis); }}
              onChange={event => adjust(axis, event.currentTarget.valueAsNumber)} />
            <output>{grip ? Math.round(100 * value / max) + '%' : degrees(value)}</output>
          </label>;
        })}
      </div>
      <div className="motion-actions">
        <label>Duration <input type="number" min={minimumDuration} max={5000} step={100} value={duration}
          aria-label="Duration in milliseconds" onChange={event => setDuration(Number(event.target.value))} /> ms</label>
        <button type="button" className="send" disabled={blocked || !validDuration}
          onClick={() => void simulation.pose({ duration_ms: duration, frames }).catch(() => {})}>Preview in Webots</button>
      </div>
      <form className="motion-save" onSubmit={event => { event.preventDefault(); save(); }}>
        <input aria-label="Clip name" placeholder="Name this clip" value={saveName} maxLength={48}
          onChange={event => setSaveName(event.target.value)} />
        <button type="submit" className="secondary" disabled={!saveName.trim() || !validDuration}>Save clip</button>
        {saved.length > 0 && <select aria-label="Load saved clip" value="" onChange={event => load(event.target.value)}>
          <option value="">Load clip</option>
          {saved.map(clip => <option key={clip.name} value={clip.name}>{clip.name}</option>)}
        </select>}
      </form>
      {saveStatus && <p role="status">{saveStatus}</p>}
    </div> : <div className="voice-motion">
      <form onSubmit={event => { event.preventDefault(); void sendCommand(command); }}>
        <input aria-label="Motion command" maxLength={160} value={command} placeholder="Turn your head left"
          onChange={event => setCommand(event.target.value)} />
        <button type="submit" className="send" disabled={blocked || microphone.busy || !command.trim()}>Move NAO</button>
      </form>
      <div className="examples">{commandExamples.map(example => <button key={example} type="button"
        onClick={() => setCommand(example)}>{example}</button>)}</div>
      <div className="motion-actions">
        <button type="button" className="secondary" disabled={!microphone.supported || blocked || (microphone.busy && microphone.status !== 'recording')}
          onClick={() => { if (microphone.status === 'recording') microphone.stop(); else void microphone.start(); }}>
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
