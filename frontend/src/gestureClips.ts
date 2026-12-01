const clips = {
  NEUTRAL_01: { left: 0, right: 0, pitch: 0.06, tilt: 0 },
  JOY_01: { left: 0.65, right: 0.65, pitch: -0.15, tilt: 0.09 },
  SADNESS_01: { left: 0, right: 0, pitch: 0.34, tilt: 0.08 },
  CONCERN_01: { left: 0.12, right: 0.37, pitch: 0.22, tilt: -0.13 },
  SURPRISE_01: { left: 0.54, right: 0.54, pitch: -0.25, tilt: 0 },
  EXCITEMENT_01: { left: 0.8, right: 0.95, pitch: -0.19, tilt: 0.13 },
};

export type GestureId = keyof typeof clips;
export type Motion = { token: number; id: GestureId; duration: number };

export function approvedGesture(id: string, duration: number) {
  if (!Object.hasOwn(clips, id) || !Number.isInteger(duration) || duration < 300 || duration > 2000) return null;
  return { id: id as GestureId, duration };
}

export function sampleGesture(id: GestureId, progress: number) {
  const clip = clips[id];
  const phase = Math.max(0, Math.min(1, progress));
  const strength = Math.sin(Math.PI * phase) ** 2;
  const wave = id === 'EXCITEMENT_01' ? 0.85 + 0.15 * Math.cos(phase * 6 * Math.PI) : 1;
  return {
    left: clip.left * strength,
    right: clip.right * strength * wave,
    pitch: clip.pitch * strength,
    tilt: clip.tilt * strength,
  };
}
