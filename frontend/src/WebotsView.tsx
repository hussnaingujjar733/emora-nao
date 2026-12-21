import { useEffect, useState } from 'react';

const staleAfterMs = 1800;
const jointLabels: Record<string, string> = {
  HeadYaw: 'head',
  LShoulderPitch: 'left shoulder', RShoulderPitch: 'right shoulder',
  LElbowRoll: 'left elbow', RElbowRoll: 'right elbow',
  LWristYaw: 'left wrist', RWristYaw: 'right wrist',
  LHipPitch: 'left hip', RHipPitch: 'right hip',
  LKneePitch: 'left knee', RKneePitch: 'right knee',
  LAnklePitch: 'left ankle', RAnklePitch: 'right ankle',
};

type JointPoint = { name: string; x: number; y: number };
type Frame = { url: string; aspect: number; joints: JointPoint[] };

function readJointPoints(header: string | null): JointPoint[] {
  if (!header) return [];
  try {
    const data: unknown = JSON.parse(header);
    if (!data || typeof data !== 'object') return [];
    return Object.entries(data).flatMap(([name, point]) => {
      if (!Object.hasOwn(jointLabels, name) || !Array.isArray(point) || point.length !== 2) return [];
      const [x, y] = point;
      return typeof x === 'number' && typeof y === 'number' && x >= 0 && x <= 1 && y >= 0 && y <= 1
        ? [{ name, x, y }] : [];
    });
  } catch {
    return [];
  }
}

export function WebotsView({ selectedJoint, onSelectJoint }: {
  selectedJoint?: string;
  onSelectJoint?: (name: string) => void;
}) {
  const [frame, setFrame] = useState<Frame>();
  const [stale, setStale] = useState(false);
  const [markersVisible, setMarkersVisible] = useState(true);

  useEffect(() => () => {
    if (frame) URL.revokeObjectURL(frame.url);
  }, [frame]);

  useEffect(() => {
    const abort = new AbortController();
    let timer: number | undefined;
    let lastFrame: string | null = null;
    let lastFresh = 0;

    async function refresh() {
      if (!document.hidden) {
        let next: string | undefined;
        try {
          const response = await fetch('/api/simulator/frame.jpg', {
            signal: AbortSignal.any([abort.signal, AbortSignal.timeout(1500)]),
          });
          if (!response.ok) throw new Error('Pending simulator frame');
          const frameId = response.headers.get('X-Webots-Frame');
          if (!frameId || frameId !== lastFrame) {
            next = URL.createObjectURL(await response.blob());
            const picture = new Image();
            picture.src = next;
            await picture.decode();
            if (abort.signal.aborted) return;
            setFrame({ url: next, aspect: picture.naturalWidth / picture.naturalHeight,
              joints: readJointPoints(response.headers.get('X-Webots-Joints')) });
            next = undefined;
            lastFrame = frameId;
            lastFresh = performance.now();
          }
          if (!abort.signal.aborted) setStale(performance.now() - lastFresh > staleAfterMs);
        } catch {
          if (!abort.signal.aborted) setStale(true);
        } finally {
          if (next) URL.revokeObjectURL(next);
        }
      }
      if (!abort.signal.aborted) timer = window.setTimeout(refresh, 200);
    }

    void refresh();
    return () => {
      abort.abort();
      window.clearTimeout(timer);
    };
  }, []);

  if (!frame) return <div className="webots-placeholder" role="status">Waiting for the Webots viewport…</div>;
  const canSelect = Boolean(onSelectJoint && frame.joints.length && !stale);
  const visible = canSelect && markersVisible;
  const marker = selectedJoint?.replace('HeadPitch', 'HeadYaw').replace('ElbowYaw', 'ElbowRoll').replace('ShoulderRoll', 'ShoulderPitch');
  return <>
    <div className="webots-frame-area">
      <div className="webots-frame-picture" style={{ aspectRatio: frame.aspect, width: `min(100%, ${100 * frame.aspect}cqh)` }}>
        <img className="webots-frame" src={frame.url} alt="Live Webots NAO simulation" />
        {visible && <div className="joint-markers" role="group" aria-label="Robot joints">
          {frame.joints.map(point => <button key={point.name} type="button" className="joint-marker"
            aria-label={'Select ' + jointLabels[point.name]} title={jointLabels[point.name]}
            aria-pressed={point.name === marker} data-right={point.name.startsWith('R')}
            style={{ left: point.x * 100 + '%', top: point.y * 100 + '%' }}
            onClick={() => onSelectJoint?.(point.name)} />)}
        </div>}
      </div>
    </div>
    {stale
      ? <span className="webots-camera-label webots-camera-label--stale" role="status">Last frame · reconnecting</span>
      : <span className="webots-camera-label">Live Webots camera</span>}
    {canSelect && <button className="secondary joint-marker-toggle" type="button" aria-pressed={markersVisible}
      onClick={() => setMarkersVisible(!markersVisible)}>Joint markers</button>}
  </>;
}
