import { useEffect, useState } from 'react';

export function WebotsView() {
  const [frame, setFrame] = useState<string>();
  useEffect(() => {
    const abort = new AbortController();
    let displayed: string | undefined;
    let timer: number | undefined;

    function display(next?: string) {
      if (displayed) URL.revokeObjectURL(displayed);
      displayed = next;
      setFrame(next);
    }

    async function refresh() {
      if (!document.hidden) {
        let next: string | undefined;
        try {
          const response = await fetch('/api/simulator/frame.jpg', {
            signal: AbortSignal.any([abort.signal, AbortSignal.timeout(2000)]),
          });
          if (!response.ok) throw new Error('Pending simulator frame');
          next = URL.createObjectURL(await response.blob());
          const picture = new Image();
          picture.src = next;
          await picture.decode();
          if (!abort.signal.aborted) display(next);
        } catch {
          if (!abort.signal.aborted) display();
        } finally {
          if (next && displayed !== next) URL.revokeObjectURL(next);
        }
      }
      if (!abort.signal.aborted) timer = window.setTimeout(refresh, 250);
    }

    void refresh();
    return () => {
      abort.abort();
      window.clearTimeout(timer);
      if (displayed) URL.revokeObjectURL(displayed);
    };
  }, []);

  return frame ? <>
    <img className="webots-frame" src={frame} alt="Live Webots NAO simulation" />
    <span className="webots-camera-label">Live Webots camera</span>
  </>
    : <div className="webots-placeholder" role="status">Waiting for the Webots viewport…</div>;
}
