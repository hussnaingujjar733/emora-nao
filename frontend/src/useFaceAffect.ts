import type { FaceLandmarker } from '@mediapipe/tasks-vision';
import { useEffect, useState } from 'react';
import { classifyFaceBlendshapes, type VisualAffect } from './faceAffect';

const visionVersion = '1.5.0';
const wasmUrl = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${visionVersion}/wasm`;
const modelUrl = 'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task';

export function useFaceAffect(video: HTMLVideoElement | null, enabled: boolean) {
  const [cue, setCue] = useState<VisualAffect | null>(null);
  const [status, setStatus] = useState<'off' | 'loading' | 'ready' | 'error'>('off');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!enabled || !video) {
      setCue(null);
      setStatus('off');
      setError('');
      return;
    }

    const target = video;
    let active = true;
    let frame = 0;
    let lastInference = 0;
    let previousEmotion: VisualAffect['emotion'] | null = null;
    let repeats = 0;
    let landmarker: FaceLandmarker | undefined;
    setCue(null);
    setStatus('loading');
    setError('');

    async function start() {
      try {
        const { FaceLandmarker, FilesetResolver } = await import('@mediapipe/tasks-vision');
        const vision = await FilesetResolver.forVisionTasks(wasmUrl);
        const task = await FaceLandmarker.createFromOptions(vision, {
          baseOptions: { modelAssetPath: modelUrl, delegate: 'CPU' },
          runningMode: 'VIDEO',
          numFaces: 1,
          outputFaceBlendshapes: true,
        });
        if (!active) {
          task.close();
          return;
        }
        landmarker = task;
        setStatus('ready');
        detect();
      } catch {
        if (!active) return;
        setStatus('error');
        setError('Local expression analysis could not load. Camera preview is still available.');
      }
    }

    function detect() {
      if (!active || !landmarker) return;
      const now = performance.now();
      if (target.readyState >= HTMLMediaElement.HAVE_CURRENT_DATA && now - lastInference >= 700) {
        lastInference = now;
        try {
          const result = landmarker.detectForVideo(target, now);
          const next = result.faceBlendshapes[0]
            ? classifyFaceBlendshapes(result.faceBlendshapes[0].categories) : null;
          const emotion = next?.emotion ?? null;
          repeats = emotion && emotion === previousEmotion ? repeats + 1 : 0;
          previousEmotion = emotion;
          setCue(next && repeats >= 1 ? next : null);
        } catch {
          if (active) {
            setStatus('error');
            setError('Local expression analysis stopped. Turn it off and on to retry.');
          }
          return;
        }
      }
      frame = window.requestAnimationFrame(detect);
    }

    void start();
    return () => {
      active = false;
      window.cancelAnimationFrame(frame);
      landmarker?.close();
    };
  }, [enabled, video]);

  return { cue, status, error };
}
