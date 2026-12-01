# Product specification

EMORA-NAO studies whether uncertainty-aware adaptation and repair improve emotional appropriateness, naturalness, engagement and perceived trust relative to neutral generative interaction.

## Current interaction contract

1. The studio sends text and an optional UUID to POST /api/interactions.
2. The backend reads the session's last interpreted affect and derives a provisional interpretation. Conflicting cues and negation can trigger clarification. An explicit correction with an unambiguous cue records a repair.
3. The dialogue service supplies a deterministic or structured model reply. Gestures are generated exclusively by local policy from the independently selected robot expression.
4. The registry validates one of six approved browser visual gestures. Mock execution is recorded separately from 3D playback and physical execution.
5. The studio shows the result and offers browser speech synthesis. The backend retains per-session structured metrics. Session log access is suitable for the trusted development instance only.

GET /api/health checks the event store. GET /api/gestures describes the registry. GET /api/sessions/{session_id}/events returns up to 100 logged interactions in chronological order.

## Research targets

Condition A uses scripted neutral interaction. Condition B uses the same model and scenarios as condition C with neutral expression. Condition C enables uncertainty-aware emotional adaptation and repair. An ablation disables explicit repair while holding other settings fixed. Persist condition configuration and compare latency, errors, agreement, clarifications, repair and perceived outcomes with an approved study protocol.

Browser animation, physics simulation and physical execution require separate evidence and approval. The humanoid is an original generic visual model.
