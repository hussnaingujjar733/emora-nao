import { useEffect, useState } from 'react';

const staleAfterMs = 1800;

export function WebotsView() {
  const [frame, setFrame] = useState<string>();
  const [stale, setStale] = useState(false);

  useEffect(() => () => {
    if (frame) URL.revokeObjectURL(frame);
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
            setFrame(next);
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

  return frame ? <>
    <img className="webots-frame" src={frame} alt="Live Webots NAO simulation" />
    {stale
      ? <span className="webots-camera-label webots-camera-label--stale" role="status">Last frame · reconnecting</span>
      : <span className="webots-camera-label">Live Webots camera</span>}
  </>
    : <div className="webots-placeholder" role="status">Waiting for the Webots viewport…</div>;
}
