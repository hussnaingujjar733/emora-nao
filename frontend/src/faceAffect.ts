export type VisualAffect = {
  emotion: 'joy' | 'sadness' | 'anger' | 'surprise';
  score: number;
};

type Blendshape = { categoryName: string; score: number };

function average(scores: Record<string, number>, names: string[]) {
  return names.reduce((total, name) => total + (scores[name] ?? 0), 0) / names.length;
}

export function classifyFaceBlendshapes(categories: Blendshape[]): VisualAffect | null {
  const scores = Object.fromEntries(categories.map(item => [item.categoryName, item.score]));
  const candidates: VisualAffect[] = [
    { emotion: 'joy', score: average(scores, ['mouthSmileLeft', 'mouthSmileRight']) },
    { emotion: 'sadness', score: average(scores, ['browInnerUp', 'mouthFrownLeft', 'mouthFrownRight']) },
    { emotion: 'anger', score: average(scores, ['browDownLeft', 'browDownRight', 'eyeSquintLeft', 'eyeSquintRight']) },
    { emotion: 'surprise', score: average(scores, ['jawOpen', 'eyeWideLeft', 'eyeWideRight']) },
  ];
  candidates.sort((left, right) => right.score - left.score);
  const [first, second] = candidates;
  if (first.score < 0.55 || first.score - second.score < 0.12) return null;
  return first;
}
