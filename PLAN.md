# Development roadmap

- Completed first slice: project structure, API health, credential-free dialogue, separate affect states, heuristic clarification and correction, gesture registry, mock adapter, browser studio, telemetry and cloud tests.
- Implemented and mock-tested: opt-in OpenAI adapter, bounded dialogue context, schema validation, timeout/fallback and usage estimates.
- Implemented: microphone permission and cancellation, offline transcription with synthetic fixtures, event-driven speech and approved visual gestures, and browser playback timing.
- Implemented: A/B/C session policies, strict OpenAI reply and affect schema, session timing persistence and CSV/JSON exports, plus reproducible recognition benchmarking.
- Next: run the device acceptance checklist and benchmark both recognizers on licensed labelled English speech after obtaining approved model access. Validate live OpenAI only after explicit authorization.
- Research: session/condition controls, scripted and generative baselines, repair ablation, scenario replay, agreement and latency measurements, CSV/JSON exports and statistical templates.
- Studio: dedicated Overview, Live Interaction, 3D Robot, Emotion Monitor, Behaviour Library, Experiment Studio, Analytics and Settings views.
- Deployment: verify hosting limits and costs, add HTTPS, authentication, rate limiting, persistence and secrets configuration.
- Physical NAO: verify the read-only identity probe with the lab robot and its SDK. Prepare supervised validation of separately reviewed physical behaviors.
- Robot adapter framework: expose strict mock, Webots and future NAOqi adapter metadata and movement gates. Add vendor-specific physical behaviors only after lab approval and emergency-stop validation.
- Thesis: the [technical manuscript](thesis/THESIS_DRAFT.md) reports a reference benchmark and matched baseline and revised-policy runs. The portable [Overleaf source](thesis/overleaf/) compiles with XeLaTeX. Institutional formatting and any future approved participant study have separate requirements.

The Webots NAO bridge now runs neutral, joy and concern clips for the exam scenario. Finish local desktop acceptance before freezing the simulated study protocol. Real model benchmarking and participant ethics approval remain separate tasks.

The B/C rehearsal profile fixes prompt text, scenario order and expected gesture, clarification and repair events. The automated runner has completed all 20 turns. Explicit study-mode B/C has been verified with the pinned local Qwen model. The next live-dialogue gate is to freeze the model and scenario, approve the protocol, and validate device playback and timing on the intended private setup. The paid model-pilot route remains subject to separate authorization.

The in-browser reference comparison now runs all three conditions and exports their results without affecting the active conversation. Validate the full simulated NAO workflow from a user-facing HTTPS session, including spoken reply timing and gesture perception, before treating it as study evidence.

The optional Render Webots deployment profile includes a simulator readiness probe. Publish it on an authorized full-simulator instance and confirm the camera, gesture acknowledgements and setup checklist over its public HTTPS origin.

Use the optional pinned local model profile for a no-paid-API B/C pilot on a computer or Codespace with sufficient resources. Compare repeat runs under the same model, prompts and timing protocol before drawing conclusions about emotional appropriateness or response quality.

Start the live NAO Codespaces configuration and verify private HTTPS on port 7860. Run the hands-free acceptance steps on a user device and check audible playback, silence detection, gesture onset and interruption in that session.

The labelled emotion benchmark measures agreement and motion delivery using local Qwen3, Chromium and Webots. Use a separate development set to refine interpretation, then compare the frozen text baseline with a voice-prosody prototype on labelled spoken inputs. Build matched neutral and expressive replays before an approved observer study.

The Studio can reposition the real Webots observer camera from Chromium. If browser-side rendering is needed for the study, verify that the pinned R2025a renderer loads from the intended Codespaces origin before comparing client-side interaction and rendering latency to the existing Webots camera feed.

## Motion Studio and live voice control

Stabilize the Webots viewport and speech-to-motion timing first. Keep the last good camera frame during a brief outage, indicate when it is stale and verify recovery on the Windows setup. Compare typed and spoken versions of the same exchange to distinguish recognition, dialogue and motion failures. Provide manual stop and controller acknowledgement before expanding motion controls.

### Inspect and edit the simulated NAO

- Add a joint overlay to the viewport with selectable joint pivots and axes. List every controllable joint exposed by the Webots NAO V5, including the head, arms, wrists, hands, hips, knees and ankles where the model exposes them. Show the requested target, measured position, travel limits and coupled joints.
- Let the operator adjust individual joints or body groups, mirror poses, and return to the default pose. Build pose and animation tracks with keyframes, timing, easing and speech cue markers. Support scrubbing, preview, undo, versioned saves and reusable clips.
- Validate edits as simulated trajectories against joint coupling, travel, speed, collision and balance checks. Preview drafts in an editing session. Publish reviewed versions to the clip library for live playback. Keep the existing gesture library available throughout the rollout.

### Control motion during live conversation

- Add an explicit simulation motion mode accessible by voice and text. Start with one active speaker and a visible transcript. Show the interpreted command and preview balance-sensitive movements before execution. Ask for the side, direction or target when the request is unclear. Keep an accessible Stop control available.
- Map requests such as “turn your head left,” “raise your right hand,” and “bend your left knee a little” to supported actions. Validate the selected body part, side, direction, permitted amount, current pose and availability against a defined action schema. Use the same reviewed motion library for spoken commands and manually triggered clips. Route descriptions such as “my knee hurts” to dialogue.
- Show a user webcam alongside the Webots camera when enabled. Use local presence or orientation cues to help manage speaker attention. Keep the spoken or typed request as the trigger for motion. Offer a recorded-command test without webcam permission and keep raw video out of research exports.
- Record the interpreted request, clip version, expected and measured positions, controller confirmation, latency and interruption result. Ask for clarification after uncertain recognition. Return to a validated rest pose when stopping permits it. The editing and spoken-control workflows target Webots.

### Acceptance sequence

1. Inspect and edit one head, wrist and knee joint. Save a custom clip, reload it and verify playback through simulated joint feedback.
2. Run the same command set through text and the Windows microphone. Cover left and right targets, ambiguous and negated phrases, unsafe poses, unsupported movements, background speech, Stop during playback and reconnect after a camera drop.
3. Once command handling is reliable, use the same validated clip workflow for emotional expression. Track command success separately from emotional interpretation, perceived expression and conversational repair. Keep operator motion commands outside the reference A/B/C comparison so the experimental conditions remain comparable.

The Webots implementation covers last-frame recovery, per-joint readouts, head and arm pose editing including wrists and grouped grips, and the six approved head, hand and knee actions. The leg editor now supports linked bilateral pitch and uses torso and foot sensors to check balance. Saved clips can be matched by name in a recorded command and replayed after confirmation. Re-run the acceptance sequence on Windows before extending editing to independent leg motion and additional joints. The live joint overlay now selects real simulated pivots and opens their controls. Completed Webots previews can now be assigned to Joy, Concern or Relief for standalone Condition C dialogue. The reviewed clip ID and expression appear in the research exports. The next comparison pairs typed and recorded turns to measure intent, expression and speech-to-motion timing before evaluating camera-assisted attention cues.

## Emotion Evaluation Studio and gesture repair

1. Capture a versioned set of silent Webots NAO clips. Match camera and framing within a trial. Include a controlled timing variation and front and three-quarter views for separate comparisons.
2. Build a blind two-stage evaluation with counterbalanced fixed and confusion-aware repair. Give every trial two clips, conceal target and strategy, persist progress and keep playback failures separate from guesses.
3. Export traceable CSV and JSON and show recognition, repair, confusion and participant-paired differences in the researcher view. Keep the bundled demonstration and any approved study data separate.
4. Verify actual simulator captures, browser playback, resume, view balance, blind payloads, duplicate submissions and exports. Evaluate speech–gesture offsets as a secondary comparison with controlled audio after the silent workflow is stable.

## Windows desktop and hardware handoff

Run the Windows launcher checklist on the target laptop with the default and USB media devices. Verify an existing session after stopping and starting Docker. Record the school NAO's real model, firmware and compatible SDK using the read-only lab probe. Use that result to plan a supervised test of a separately reviewed physical behavior.
