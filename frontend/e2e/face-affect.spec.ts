import { expect, test } from '@playwright/test';
import { classifyFaceBlendshapes } from '../src/faceAffect';

test('only distinct, strong blendshape cues are surfaced as provisional expressions', () => {
  expect(classifyFaceBlendshapes([
    { categoryName: 'mouthSmileLeft', score: 0.91 },
    { categoryName: 'mouthSmileRight', score: 0.89 },
  ])).toEqual({ emotion: 'joy', score: 0.9 });

  expect(classifyFaceBlendshapes([
    { categoryName: 'mouthSmileLeft', score: 0.2 },
    { categoryName: 'mouthSmileRight', score: 0.2 },
  ])).toBeNull();
  expect(classifyFaceBlendshapes([
    { categoryName: 'mouthSmileLeft', score: 0.8 },
    { categoryName: 'mouthSmileRight', score: 0.8 },
    { categoryName: 'browInnerUp', score: 0.76 },
    { categoryName: 'mouthFrownLeft', score: 0.76 },
    { categoryName: 'mouthFrownRight', score: 0.76 },
  ])).toBeNull();
});
