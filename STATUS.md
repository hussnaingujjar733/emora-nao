# Development status

The release baseline from PR #1 passed both GitHub checks. The research milestone extends that baseline with fixed A/B/C session conditions, guarded OpenAI affect outputs, SQLite playback timing and CSV/JSON exports. The OpenAI path was exercised with mocks and paid requests disabled.

PocketSphinx remains the live recognizer. The benchmark reports WER and processing latency on three labelled synthetic clips. Faster-Whisper installed, but Cloud egress denied the model download. A local model directory can complete the comparison.

Physical microphone permissions, audible playback, perceived synchronization, Firefox and Safari capture, recognizer performance on human speech and physical NAO remain unverified. Follow BROWSER_ACCEPTANCE.md on a user device.

Next milestone: run the browser checklist and compare both recognizers on a licensed English corpus. A paid OpenAI smoke test requires explicit authorization and account access.

The Experiment Studio reference rehearsal supports versioned prompts, saved run history and A/B/C demo comparisons. It submits text using deterministic dialogue. API study sessions fix the condition, mode, scenario and optional pseudonymous participant metadata for the run, and B/C require successful model inference. The separate model-pilot route retains its per-process request ceiling. See [the live-study workflow](thesis/PILOT_RUNBOOK.md#local-qwen-study-smoke-test).

Comparison exports distinguish backend, provider and turn-to-playback timings and count confirmed deliveries once per turn. Condition C records the reason for proactive clarification, including text-only affect ambiguity. Voice turns track transcription presence, and named scenarios record their version. Native Webots and local Qwen checks passed for the implementation on GitHub in PR #32. Target-device and approved participant verification remain pending.

## Simulated NAO

A Webots R2025a Python controller connects the official NAO V5 world to EMORA. The Studio can play NEUTRAL_01, JOY_01 and CONCERN_01 for a recorded turn. Results use simulator time and are included in session exports. The local launcher keeps paid APIs disabled. Combined playback queues Webots when the browser signals speech start. Browser and controller timing records are linked in the exports. See simulation/README.md for audible playback and perceived synchronization checks on the final device.

The versioned B/C software pilot completed both scenario orders in Webots through Chromium and produced a [comparison report](thesis/PILOT_RESULTS.md). The corpus benchmark uses JiWER. An authorized live model trial, a Faster-Whisper model snapshot and final user-device audio checks remain outstanding.

The guided device check provides a short microphone phrase test, a browser speech check and a fixed Webots motion. It separates automatic event checks from user observations and exports a diagnostic report without audio or transcript. The diagnostic turn is excluded from experiment scenarios and comparisons.

The Studio demo has a single-origin Docker deployment package and Render configuration. Public service creation requires a hosting account. The desktop launcher and optional Webots Docker image can serve the actual simulator camera inside the Studio. The browser-only image remains the default.

## Interactive research workspace

The main workspace puts the robot, conversation and condition controls together. Experiment Studio can run a cancellable reference comparison across A, B and C with the same prompts in independent sessions. Live Webots view queues an approved clip when a turn is sent, and reply playback coordinates supported clips with browser speech. The Render Free package uses the browser avatar. The Webots container runs the NAO simulation on a host sized for the simulator, and the optional model pilot requires authorization before any paid request.

## Render deployment package for Webots

The optional `render.webots.yaml` Blueprint defines a separate full simulator service for Render's 1 CPU / 2 GB instance. The container uses Render's port and exposes a readiness probe that requires a live controller and a current camera frame. The full service uses a paid Render instance. The separate `render.yaml` remains the Free browser avatar service. Both default to local dialogue with paid API requests disabled.

## Local generative dialogue

An opt-in Qwen3 CPU setup serves B and C through a loopback-only llama.cpp connection. It shares the existing structured reply and gesture policies, retains bounded session context, logs token usage, and falls back to deterministic dialogue if generation fails. The dashboard identifies local inference and reports model timing. The Docker target `webots-local-model` packages the model, simulator and Studio together. The original Render profiles continue to use deterministic dialogue by default.

## Hands-free voice

Conversation sessions can use silence to finish a voice turn, submit the transcript and speak the reply with the approved gesture. The microphone releases during inference and playback, then reopens after playback. Stop, tab visibility, input errors and playback failures end the automatic loop. The combined profile was exercised in Chromium with prerecorded audio and instrumented speech events. Launching the user's Codespace requires their GitHub account because the current GitHub integration returned HTTP 403 for Codespaces access.

## Live NAO browser launch

The selectable Codespaces configuration runs the pinned Webots and Qwen3 image and forwards Studio on port 7860. Existing Codespaces can run the same launcher from the terminal. The viewport labels the Webots camera after decoding a frame and links to the launch instructions from browser-avatar deployments. The remaining preview milestone is a private Codespaces HTTPS run, followed by the device acceptance checklist.

## Emotion coverage in the live simulator

Condition C has distinct labels for anger, frustration, fear and relief. Direct self-reports can override conflicting model affect, and ambiguous input can still prompt clarification. The robot uses supportive concern for difficult feelings and joy for relief. The live NAO has additional fixed clips for surprise and excitement. Experiment Studio includes a versioned emotion-coverage rehearsal, and the session CSV exports the interpreted affect and selected expression and clip. The existing exam rehearsal retains the original labels.

## Labelled emotion benchmark

The standalone benchmark drives Condition C through Chromium against the local Qwen3 and Webots profile. A versioned set of 40 synthetic prompts balances five target robot expressions. The runner records interpretation, selected and completed gesture, clarification, repair and three separate timing clocks. Its CSV and JSON retain errors and model fallbacks. See [the benchmark guide](thesis/EMOTION_BENCHMARK.md) for the software results and validation limits.

## Robot adapter framework

EMORA now exposes a strict mock, Webots and future NAOqi/NAOqi physical adapter contract. The API reports registered adapters and movement gates. Webots retains its existing simulator queue, while the NAOqi adapter is read-only and physical movement remains disabled. Arbitrary joint commands are outside the adapter contract; any physical robot integration requires a vendor adapter, reviewed behaviors, supervision and an emergency-stop path.

## Physical NAO lab handoff

The lab CLI plans a gesture from EMORA's existing registry and reads identity from an explicitly selected NAOqi endpoint. The SDK worker uses a separately selected interpreter. The Studio's simulation remains the verified movement backend. The lab robot check is pending. See the [handoff guide](hardware/README.md).

## Expressive Webots motions and gesture previews

The live camera has an enlarged layout and one-click previews for the supported fixed Webots clips. The default expressive motion profile uses staged poses for joy, concern, surprise, excitement and sadness. The baseline profile reproduces the original controller motions. Motion profile is reported in session and benchmark exports. Preview jobs use the simulator queue independently of study sessions.

## Interactive Webots camera

Studio can orbit, tilt and zoom the separate camera observer in the Webots NAO V5 world, with three presets and an exact reset to the original view. The camera is shared by viewers of the same simulator instance. Chromium verified the controls with native Webots frames and an approved Joy clip. Production previews use Webots-rendered JPEG frames. Browser-side Webots rendering remains pending.

## Local model downloads on slow connections

The installer now obtains a fresh Docker Hub token for each pinned Qwen asset and retries once after an authorization error. The Docker build caches verified downloads and retries interrupted Webots transfers over HTTP/1.1. The Windows build that reported HTTP 401 still needs a successful rerun on the affected PC.

## CPU VM local-model defaults

The Webots/Qwen Docker target defaults llama.cpp to a 1024-token context, two CPU threads, and smaller 128/64 batch sizes. `EMORA_LLM_CTX_SIZE` and `EMORA_LLM_THREADS` can override these settings at container runtime. Azure VM startup and memory use remain unverified.

## Motion Studio and controller-confirmed Stop

The Webots view retains its last decoded image during a frame outage and shows when it is reconnecting. The controller checks for cancellation during a clip and reports its settled outcome. Restricted local tests observed gesture start within 111–121 ms of instrumented speech start across five loops. Perceived synchronization and Windows performance still require the device checklist.

Motion Studio shows the simulator's reported joints, edits and saves head and shoulder keyframes, and previews fixed head, hand and knee commands from text or an editable voice transcript. The optional webcam is a local preview. Hands-free conversation can pause for transcript review. A local Faster-Whisper snapshot is optional, with PocketSphinx available as fallback.

## Arm and hand pose editing

Motion Studio has left and right arm groups with elbow rotation, elbow bend, wrist yaw and a grouped finger grip. A single keyframe can contain both arms and the head. Mirroring accounts for axis direction and leaves grip intensity intact. The saved clip format retains clips authored before this change. Webots validates operator previews against its joint limits before execution.

## Linked leg keyframes and saved voice replay

The pose editor links both hips, knees and ankles in the sagittal plane, displays torso tilt and foot loads, and gates leg previews on support under both feet. Webots checks for balance loss during playback, ramps to rest after Stop and confirms the settled posture. The same saved clip can be reopened through Motion Studio's typed or recorded voice commands. The browser matches the name locally and displays an explicit confirmation before sending the clip to Webots.

## Clickable Webots joint overlay

Motion Studio projects 13 joint pivots from the running NAO V5 into the matching camera frame. A selected marker opens the measured and commanded values and the related head, arm or linked-leg slider. The layer follows orbit, zoom and motion. The camera retains its last image and temporarily suspends the overlay when fresh frames are unavailable.


## Reviewed emotion clips

Motion Studio can assign an exact, successfully previewed clip to Joy, Concern or Relief. The native Webots controller plays matched clips for standalone Condition C turns and applies the same pose and balance checks used by manual previews. Uncertain turns, unavailable clips, A/B conditions and named scenarios use their existing gesture policies. Session JSON and CSV record the reviewed clip ID and expression alongside the timing record when a custom clip is selected for Webots playback.


## Indirect surprise and excitement

Condition C recognizes supported indirect expressions such as “I never saw that coming” and “I can hardly wait”. The adaptive model receives guidance on expectation and anticipation when the local rules find no clear cue. Conflict and correction checks run before the interaction selects an approved gesture. Condition A and B keep their neutral gesture policy.

## Emotion Evaluation Studio

The independent evaluation runner presents two silent NAO clips on every trial. Counterbalanced fixed and confusion-aware strategies select only frozen recordings. Trials save each guess and optionally confidence, survive browser reloads and flag media failures separately. The 16 rehearsal clips and two timing clips are pre-recorded, checksum-verified WebM assets copied with `backend/`; Webots does not generate them at runtime. The API logs pack loading and clip-serving paths, distinguishes missing or empty media, and serves `video/webm` with byte-range support. Playback errors distinguish decode/format failures from network failures, identify possible unsupported VP9/WebM playback, and allow retry. The researcher view provides paired recovery differences, per-view summaries, confusion matrices and CSV/JSON exports. The clips use approved native Webots Joy and Concern previews with timing variants and two camera views. The separate timing preview muxes the same gesture and spoken line with two controlled offsets.

If WebM playback fails in rehearsal, participants can play an H.264 MP4 copy and continue the current trial. The approved study pack still serves only its checksum-verified WebM clips.

The operator-key-protected roster supports `P01` through `P10`. Each private invitation opens one saved blind run for its code. The roster shows progress, supports invitation replacement and excludes withdrawn runs from coded CSV and JSON exports. Study invitations require a separate eight-trial study pack and operator confirmation that approved consent was recorded. An eight-trial rehearsal roster is available for synthetic dry runs. [Roster workflow](thesis/GESTURE_REPAIR_STUDY.md#participant-roster)

The bundled mappings are illustrative. Human calibration, an independently frozen study pack and supervisor and ethics approval precede participant evaluation. Rehearsal and approved-study data are separate. See [the study workflow](thesis/GESTURE_REPAIR_STUDY.md). The [draft observer protocol](thesis/GESTURE_OBSERVER_PROTOCOL.md) specifies independent calibration, participant procedures, paired recovery and missing-response handling for review before recruitment.

## Thesis manuscript

The [manuscript](thesis/THESIS_DRAFT.md) evaluates LLM-assisted expression selection and delivery in Webots. It distinguishes the 13 December reference benchmark, the paired baseline and revised policy runs, and the synthetic gesture-evaluation rehearsal. The paired run records and figures accompany the manuscript. The Results chapter reports three operator-run A/B/C study-mode comparisons with 45 turns, 44 recorded playback completions, local Qwen inference in B and C, and three repairs and two clarifications in C. The calibrated participant evaluation remains pending. The Discussion and limitations chapters explain the scope of each result. Human outcomes and physical NAO remain outside the reported evidence.

The [Overleaf project](thesis/overleaf/README.md) includes an A4 cover, compiled-source layout, and figures. It uses a generic academic layout. ESILV submission formatting remains to be verified against institutional requirements.

## Windows desktop launcher and local media

The launcher uses Docker Compose to start Webots on localhost, reuse an existing build and keep research sessions in a named volume. It waits for the simulator controller and camera frame before opening Studio. The default profile runs Qwen locally. Explicitly opted-in software demos remain available.

Live Interaction and Motion Studio share microphone selection. The setup check uses the same choice. The webcam preview supports local cameras and stops streams when the controls close or a device changes. The physical NAO identity probe reports V5 and V6 profile matches and retains the movement gate. Windows device acceptance, a real lab SDK connection and physical gestures require the target equipment.

Live Interaction can optionally run MediaPipe face-landmarker blendshape inference on the laptop and send only a derived expression cue and score, never a frame. In standalone Condition C, a strong cue with neutral text can trigger a neutral clarification; it cannot override text, affect A/B or scenario rehearsals, or cause a gesture. Voice recordings return a normalized RMS level alongside the offline transcript. These heuristic cues are not validated emotion recognition. Browser model-download failure leaves normal text, voice transcription and camera preview available. Software tests cover cue fusion, score gating, exports and voice-energy reporting; target-laptop accuracy and consent/usability checks remain pending.
