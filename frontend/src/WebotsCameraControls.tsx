import { useEffect, useRef, useState } from 'react';

type View = { yaw: number; pitch: number; zoom: number };
const cameraUrl = '/api/simulator/camera';
const defaultView: View = { yaw: 50, pitch: 10, zoom: 1 };

export function WebotsCameraControls() {
  const [view, setView] = useState<View>(defaultView);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const connection = useRef<AbortController | null>(null);
  const pending = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const request = useRef(Promise.resolve());

  useEffect(() => {
    const abort = new AbortController();
    connection.current = abort;
    async function readView() {
      try {
        const response = await fetch(cameraUrl, { signal: abort.signal, cache: 'no-store' });
        if (!response.ok) throw new Error();
        const { view: current } = await response.json() as { view: View | null };
        if (!abort.signal.aborted) setView(current ?? defaultView);
      } catch {
        if (!abort.signal.aborted) setError('Could not read the Webots camera position.');
      } finally {
        if (!abort.signal.aborted) setLoading(false);
      }
    }
    void readView();
    return () => {
      clearTimeout(pending.current);
      abort.abort();
    };
  }, []);

  function update(next: View | null) {
    setView(next ?? defaultView);
    clearTimeout(pending.current);
    const signal = connection.current?.signal;
    pending.current = setTimeout(() => {
      request.current = request.current.then(async () => {
        if (signal?.aborted) return;
        try {
          const response = await fetch(cameraUrl, {
            method: 'PUT', signal, headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ view: next }),
          });
          if (!response.ok) throw new Error();
          if (!signal?.aborted) setError('');
        } catch {
          if (!signal?.aborted) setError('Could not move the Webots camera. Try again.');
        }
      });
    }, 100);
  }

  return <div className="camera-controls" role="group" aria-label="Webots camera">
    <div className="camera-presets">
      <button type="button" className="secondary" disabled={loading} onClick={() => update({ yaw: 0, pitch: 10, zoom: 1 })}>Front</button>
      <button type="button" className="secondary" disabled={loading} onClick={() => update(null)}>Three-quarter</button>
      <button type="button" className="secondary" disabled={loading} onClick={() => update({ yaw: 18, pitch: 16, zoom: 1.65 })}>Close-up</button>
    </div>
    <div className="camera-sliders">
      <label>Orbit angle <input type="range" min={-180} max={180} value={view.yaw} disabled={loading}
        onChange={event => update({ ...view, yaw: event.currentTarget.valueAsNumber })} /></label>
      <label>Tilt <input type="range" min={0} max={55} value={view.pitch} disabled={loading}
        onChange={event => update({ ...view, pitch: event.currentTarget.valueAsNumber })} /></label>
      <label>Zoom <input type="range" min={0.75} max={1.65} step={0.05} value={view.zoom} disabled={loading}
        onChange={event => update({ ...view, zoom: event.currentTarget.valueAsNumber })} /></label>
    </div>
    {error && <p role="status">{error}</p>}
  </div>;
}
