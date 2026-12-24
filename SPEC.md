# Product specification

EMORA-NAO studies whether uncertainty-aware adaptation and repair improve emotional appropriateness, naturalness, engagement and perceived trust relative to neutral generative interaction.

## Current interaction contract

1. The studio sends text and an optional UUID to POST /api/interactions.
2. The backend reads the session's last interpreted affect and derives a provisional interpretation. Conflicting cues and negation can trigger clarification. An explicit correction with an unambiguous cue records a repair.
3. The dialogue service supplies a deterministic or structured model reply. Gestures are generated exclusively by local policy from the independently selected robot expression.
4. The registry validates one of six approved browser visual gestures. Mock execution is recorded separately from 3D playback and physical execution.
5. The studio shows the result and offers browser speech synthesis. The backend retains per-session structured metrics. Session log access is suitable for the trusted development instance only.

The desktop studio can optionally analyze webcam face blendshapes in the browser and attach a coarse visual-expression cue to a turn. Frames stay on the device. A high-scoring cue can only trigger a neutral clarification in standalone Condition C when text has no clear affect; direct text affect, fixed conditions and named scenarios take precedence. The cue is a heuristic and not a calibrated emotion probability. Voice turns are transcribed by the offline recognizer; normalized RMS energy is recorded as a non-emotional acoustic measurement. Neither raw audio nor video is stored.

Condition C can label joy, sadness, concern, surprise, excitement, anger, frustration, fear, relief or neutral. Direct self-reports can take precedence over a conflicting model opinion. Clear first-person statements of violated expectation or eager anticipation can also support a provisional Surprise or Excitement label. When the local check finds no clear cue, the adaptive model can infer from the context. Mixed cues still trigger clarification. Sadness, fear, anger and frustration use supportive robot concern, and relief uses the robot's joy clip. Unclear input can trigger a neutral clarification. Webots has fixed clips for the five expressions selected by this policy.

POST /api/transcriptions accepts a raw WebM, Ogg, MP4 or WAV recording, returns an editable English transcript and reports audio length and server processing time. Audio is held in memory during the request. Speech and animation share a browser coordinator. It starts an approved gesture on speech start, reports frame-based animation events and stops the active gesture on cancellation. Text-only responses can play a standalone gesture.

PUT /api/sessions/{session_id}/playback stores bounded, ordered terminal playback measurements. GET /api/sessions/{session_id}/research exports pseudonymous interaction and playback data. Session IDs provide lookup scope for the trusted development instance.

GET /api/health checks the event store. GET /api/gestures describes the registry. GET /api/sessions/{session_id}/events returns up to 100 logged interactions in chronological order.

## Research targets

Condition A uses scripted neutral interaction. Condition B uses the same model and scenarios as condition C with neutral expression. Condition C enables uncertainty-aware emotional adaptation and repair. An ablation disables explicit repair while holding other settings fixed. Persist condition configuration and compare latency, errors, agreement, clarifications, repair and perceived outcomes with an approved study protocol.

Browser animation, physics simulation and physical execution require separate evidence and approval. The humanoid is an original generic visual model.
