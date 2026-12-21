export const expressionLabels = { joy: 'Joy', concern: 'Concern', relief: 'Relief' } as const;

export type ClipExpression = keyof typeof expressionLabels;
export type ExpressionClip = { id: string; name: string; expression: ClipExpression };
export type ExpressionAssignments = Partial<Record<ClipExpression, ExpressionClip>>;

const key = 'emora-expression-clips-v1';
export const clipExpressions: ClipExpression[] = ['joy', 'concern', 'relief'];

export function loadExpressionAssignments(): ExpressionAssignments {
  try {
    const stored = JSON.parse(localStorage.getItem(key) ?? '{}');
    const assignments: ExpressionAssignments = {};
    for (const expression of clipExpressions) {
      const clip = stored?.[expression];
      if (clip?.expression === expression && typeof clip.name === 'string' && typeof clip.id === 'string'
          && /^[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}$/i.test(clip.id)) {
        assignments[expression] = clip;
      }
    }
    return assignments;
  } catch {
    return {};
  }
}

export function saveExpressionAssignments(assignments: ExpressionAssignments) {
  localStorage.setItem(key, JSON.stringify(assignments));
}

export async function reviewExpressionClip(previewId: string, expression: ClipExpression, name: string): Promise<ExpressionClip> {
  const response = await fetch('/api/simulator/expression-clips', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    signal: AbortSignal.timeout(6000),
    body: JSON.stringify({ preview_job_id: previewId, expression, name }),
  });
  const result = await response.json();
  if (!response.ok) {
    throw new Error(response.status === 404 ? 'Preview this clip again before assigning it.'
      : typeof result.detail === 'string' ? result.detail : 'Could not assign this clip.');
  }
  return result;
}
