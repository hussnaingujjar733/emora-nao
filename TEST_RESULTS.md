# Cloud verification

Python 3.12.14, Node 24.22.3, Vite 6.4.6 and system Chromium.

| Command | Observed outcome |
| --- | --- |
| `python -m pip --no-cache-dir install -r requirements.txt` | Dependencies installed in the Cloud Python environment. |
| `python -m pip --no-cache-dir check` | No broken requirements. |
| `npm --prefix frontend ci --cache /tmp/emora-npm` | Clean dependency install from the lockfile. |
| `python -m pytest -q` | 14 passed. One Starlette/AnyIO deprecation warning. |
| `npm --prefix frontend run build` | TypeScript and production build passed. Vite warned that the main chunk exceeded 500 kB. |
| `CHROMIUM_PATH=/usr/bin/chromium npx playwright test` | 1 passed from frontend/, with the Cloud Python virtual environment on PATH. The canvas was visible and all three turns displayed expected replies, gestures and telemetry. |
| `curl -fsS http://127.0.0.1:3000/api/health` | Studio proxy reached the running backend in deterministic demo and mock robot mode. |
| `curl -fsS http://127.0.0.1:3000/` | The running Vite server served the EMORA-NAO Studio shell. |

Backend tests verify SQLite persistence without transcripts, validation, session isolation, repair, clarification and failed mock execution. OpenAI tests use HTTPX mock transport and verify strict request structure, context, usage estimates and fallback. The workflow file defines GitHub Actions jobs. Hosted CI, live OpenAI, audible speech output, microphone capture, Webots and physical NAO remain unverified.

## Voice and playback milestone

| Command | Observed outcome |
| --- | --- |
| `EMORA_ENABLE_PAID_API=0 python -m pytest -q --tb=short` | 23 passed. The existing Starlette/AnyIO warning remains. |
| `npm --prefix frontend run build` | TypeScript and Vite production build passed. The bundle-size warning remains. |
| `CHROMIUM_PATH=/usr/bin/chromium npx playwright test` | 8 passed with the virtualenv on PATH. |

The audio API tests use real FFmpeg decoding and inspect the transcription of synthetic speech with PocketSphinx. They also cover invalid recordings, limits, silence, recognizer recovery, and text fallback when FFmpeg is unavailable. Chromium exercised MediaRecorder with a prerecorded virtual microphone, denied permission, cancellation before and after a stream becomes available, and transcription error recovery. Mocked speech callbacks verified start ordering, gesture duration, interruption, timeout and replay. Audible playback and physical microphone behavior remain unverified. These tests made zero paid requests.

## Release and research milestone

- PR #1 baseline `cc653f2`: both GitHub Studio checks passed.
- `EMORA_ENABLE_PAID_API=0 python -m pytest -q`: 29 passed. The existing Starlette/AnyIO warning remains.
- `npm --prefix frontend run build`: passed. Vite still reports the large 3D bundle.
- `CI=true CHROMIUM_PATH=/usr/bin/chromium npx playwright test`: 9 passed with the virtualenv on PATH.
- `python -m backend.speech_benchmark tests/fixtures/english.json`: PocketSphinx made one substitution across ten reference words (10% WER), with median processing time 360.48 ms. These are three synthetic clips. The Faster-Whisper Python package installed, but the model host returned HTTP 403, so no comparable WER or latency was measured.
- OpenAI model identifiers were checked against OpenAI's published Python SDK model catalog. HTTPX mocks verified the Responses API payload, strict output parsing, fallback and recoverable token usage. No paid calls ran.
- Added tests cover locked session condition, shared model for B/C, conservative ambiguity and repair policies, validated and idempotent terminal timing, restart persistence, session isolation and CSV/JSON export. Device audio and perceived synchronization require the real-browser checklist.

## Experiment Studio rehearsal

- `EMORA_ENABLE_PAID_API=0 python -m pytest -q`: 30 passed.
- `npm --prefix frontend run build`: passed. Existing 3D bundle size warning remains.
- `CHROMIUM_PATH=/usr/bin/chromium npx playwright test`: 10 passed with the backend virtualenv on PATH.
- The new browser test completed all A/B/C runs for one scenario, reloaded the page, opened the comparison, and verified the CSV. Backend coverage confirms the scenario bypasses a configured live provider and rejects mismatched comparisons.

## Webots NAO integration

- Backend suite: 31 passed with paid model calls disabled.
- Frontend TypeScript and Vite production build: passed. Vite retained the 3D bundle-size warning.
- Headless Chromium suite: 11 passed. The simulator UI test used controller API events to verify queueing and polling.
- Webots R2025a with the official NAO V5 model: the independent `simulation/smoke.py` test completed all six B/C jobs. A second check used Chromium to start the same six jobs from the real Studio through the running simulator. SQLite stored each controller acknowledgement. B produced three neutral clips at 640 ms each. C produced joy at 1472 ms, concern at 1280 ms, and joy after repair at 1440 ms in the browser run. Times are simulated. The controller used simulated joint feedback.
- The one-command launcher started the frontend, backend and graphical Webots process under a virtual X display. Device speech, microphone and physical hardware were outside this check. Cloud did not have an audible OpenAL device. Live paid model requests were disabled.

## Combined speech and Webots playback

- With paid APIs off, 31 backend tests and 12 Chromium tests passed. The frontend production build passed with the existing bundle-size warning.
- The combined-playback browser test verified that Webots is queued only after the browser reports speech start. JSON linked browser and controller rows, and a live session CSV contained both links and timings.
- Chromium drove the mixed-news scenario through the actual Webots R2025a NAO controller with instrumented speech start/end callbacks. B returned two neutral clips without repair. In C, clarification produced a neutral clip and the next turn repaired the interpretation and ran JOY_01. All four Webots jobs completed. Simulated durations were 672 and 640 ms in B, and 640 and 1440 ms in C. Server queue-to-start measurements were 80–142 ms in this run.
- Audible playback and perceived synchronization on a user device remain acceptance checks. No paid model calls or participant data collection took place.

## Repeatable B/C software pilot

- 33 backend tests passed with system FFmpeg and with the pinned bundled test FFmpeg. New HTTP mock tests exercised the same model schema under B and C, the local clarification and repair policy, the session lock, and the per-process model request ceiling.
- Production frontend build and 12 Chromium tests passed against system FFmpeg.
- The pilot runner completed 20 turns through the Studio and real Webots NAO V5 with instrumented browser speech. It ran both scenarios in both orders. B logged 0 clarifications and 0 repairs. C logged 2 clarifications and 4 repairs. All 20 turns had linked playback records. See [the pilot report](thesis/PILOT_RESULTS.md).
- JiWER measured PocketSphinx at 10% word error rate (one error in ten reference words), with 664.5 ms median clip processing time on the three synthetic fixtures and three repetitions. Faster-Whisper imported successfully, but Cloud still returned HTTP 403 for the official model weights. A two-engine accuracy ranking remains pending.
- No live paid calls or participant data were used.

## Guided device setup check

- 34 backend tests and 14 Chromium tests passed. TypeScript and the production frontend build passed.
- Browser tests verified automatic recording and transcription, the protected diagnostic turn, controller handoff, user confirmations, report download, and the fallback when microphone permission is denied and the simulator is offline.
- A separate end-to-end run started the check with one button on Chromium. A prerecorded virtual microphone matched the phrase, instrumented speech start/end events triggered real Webots R2025a motion, and the NAO controller reported JOY_01 complete after 1472 simulated ms. The downloaded report left both human observations unset and excluded the transcript. Browser observations included polling latency. This run did not verify audible speech, human microphone input, or perceived synchronization.

## Docker hosting package

- Backend suite: 35 passed, including serving the built Studio and API from one origin. TypeScript and the Vite production build passed.
- Built the Docker image using the Cloud proxy CA as a build-only secret. Started the image on an isolated loopback port, verified demo health, submitted the WebM fixture to the bundled FFmpeg/PocketSphinx endpoint, and loaded the 3D canvas and sent a turn in headless Chromium. The turn returned JOY_01.
- The package was tested locally. A public HTTPS deployment and on-device microphone acceptance remain unverified.

## Live Webots browser view

- Backend suite: 37 passed. TypeScript and the Vite production build passed. Chromium suite: 15 passed, including switching between the Webots frame and the browser avatar.
- Built and ran the optional Webots Docker image. At a single HTTP origin, Chromium loaded 640 × 384 frames from the Webots R2025a camera, sent a demo turn, and completed its JOY_01 job through the simulated NAO controller. The same origin decoded and transcribed the prerecorded WebM fixture. The app reported the deterministic provider.
- Public HTTPS hosting, user-device microphone and audible playback, and physical NAO remain unverified.

## Interactive workspace and reference comparison

- 37 backend tests and 17 Chromium tests passed. TypeScript and the production build passed. Chromium verified successful and cancelled reference runs, recovery, isolated conversations, separate A/B/C sessions, and approved automatic motion in the live viewport.
- A separate Chromium run against the Docker-hosted Webots R2025a NAO sent an exam prompt and observed the simulator complete JOY_01 without a second click. The same browser completed an A/B/C comparison and the backend transcribed the prerecorded WebM fixture. The simulator used the existing allowlisted controller.
- The device-check browser test submits the fixed WebM fixture to the recognizer while checking that MediaRecorder produced an upload. The independent audio test exercises the captured virtual microphone bytes through the recognizer. Hardware microphone behavior, audible speech and the public Render revision remain unverified from Cloud.

## Render full-simulator deployment profile

- 38 backend tests passed, including disabled, startup, ready, stale-frame and expired-heartbeat cases for the Webots readiness probe. The frontend build and all 17 Chromium tests passed.
- Built and ran both Docker profiles locally. In the full image, `PORT=10000` served Studio and the readiness endpoint changed from HTTP 503 during initialization to HTTP 200 after the controller and camera were ready. Chromium decoded the live camera frame and verified a simulated gesture, a second simulated gesture linked to instrumented browser speech, prerecorded transcription and A/B/C exports. The default Free profile served the Studio home and API health while simulator readiness returned HTTP 503.
- The Blueprint was parsed locally and the `1c-2g` plan identifier was checked against Render's published CLI. Activation and public HTTPS checks on Render require an authorized Render workspace. Audible output, a human microphone and physical NAO were outside these tests.

## Local Qwen3 inference with simulated NAO

- 40 backend tests passed, including HTTP-mocked local provider coverage for model identity, bounded multi-turn context, B/C policies, strict output validation and fallback recovery. TypeScript, the frontend build and 17 Chromium tests passed.
- Downloaded and verified the pinned Qwen3 GGUF and llama.cpp CPU build. Real model calls through the API returned structured responses in both B and C with zero provider charges. The scripted A control used no model call.
- Chromium ran the same mixed-news prompt in B and C against the combined Docker service. B completed a neutral Webots clip. C asked a clarification and completed `JOY_01` after an explicit correction. The three observed dialogue timings were approximately 4.2, 4.9 and 3.5 seconds, and the C export contained both simulator acknowledgements. These times describe this local run. Model accuracy, participant outcomes and public hosting of this profile remain unverified.

## Hands-free voice and Codespaces launch

- 40 backend tests passed. TypeScript, the frontend build and 20 Chromium tests passed. The new browser tests exercised Web Audio end-of-turn detection, automatic submission and playback, microphone release and restart, late reply handling after stop, and permission-denial recovery.
- Ran the combined Qwen3 and Webots Docker runtime with the rebuilt Studio. Chromium recorded a prerecorded virtual microphone fixture, sent the WebM capture to PocketSphinx after a pause, displayed a local-model reply, and observed completion of `JOY_01` linked to instrumented browser speech. The export contained both the speech and simulator runs. The listening loop restarted and was stopped from the same page.
- GitHub Codespaces returned HTTP 403 for the current integration, so no remote Codespace session or URL was started. User-device microphone behavior, audible speech and perceived synchronization remain acceptance checks.

## Live NAO browser launch

- 40 backend tests and 20 Chromium tests passed. The TypeScript and Vite production build passed with the existing bundle-size warning. Chromium verified the Codespaces launch link in the avatar view and the camera label on valid frames. A corrupted frame returned the view to the waiting status.
- Chromium opened the newly built frontend against an existing native Webots R2025a and Qwen3 installation on port 7860. It decoded changing 640 × 384 frames, received a Qwen3 reply in Condition C, and observed completion of the approved `JOY_01` job at 1440 ms of simulator time. Provider usage was reported at zero dollars.
- The Codespaces configuration files parsed as JSON. The startup script passed Bash syntax checks, and a Docker command shim verified the launch arguments and the reuse path against the live simulator readiness endpoint. Cloud ran out of Docker disk space during the test build, so a first build inside Codespaces and a forwarded HTTPS URL remain unverified. Local Chromium used text input for the real-simulator check. User-device audio, perceived synchronization and physical NAO remain outside that check.

## Emotion coverage in the live simulator

- 54 backend tests and 20 Chromium tests passed. TypeScript and the production frontend build passed with the existing bundle-size warning.
- Eight English text turns ran through the pinned local Qwen3 model and native Webots R2025a with actual controller feedback. Surprise completed in 992 simulated ms and excitement in 1632 ms. Anger, frustration and fear each completed the concern clip in 1280 ms. Relief completed joy in 1472 ms. Mixed cues in C and the corresponding neutral control in B each completed the neutral clip in 640 ms. All eight simulator completions appeared in the session exports.
- The backend checks cover negation, explicit self-reports that conflict with model output, first-person echoes, CSV affect columns, and retention of the original exam pilot label. These cases are software checks for selected English prompts. Observer recognition, speech tone, microphone behavior and physical NAO remain outside this check. No paid API calls were made.

## Labelled emotion benchmark

- 54 backend tests, 3 benchmark tests and 20 Chromium tests passed. The TypeScript and production frontend build passed with the existing chunk-size warning. The original 20-turn B/C Webots reference pilot also passed after the runner was corrected to capture the speech-linked clip.
- The full local Condition C benchmark completed 40 cases through Chromium, the pinned Qwen3 model and native Webots R2025a. The controller completed 40 clips. In 24 cases the completed clip matched the prelabelled robot expression. Robot-expression macro F1 was 0.626. All 40 rows had linked browser and controller playback records, and the runner reported zero execution errors and zero model fallbacks.
- The browser observed motion start a median 223.5 ms after instrumented speech start. The median server queue-to-start was 144.5 ms. The [benchmark guide](thesis/EMOTION_BENCHMARK.md) links the raw CSV and JSON and specifies the measurement limits. This run used synthetic text, instrumented speech events and zero paid calls.

## Physical NAO lab handoff

- 64 backend tests passed with paid API requests disabled. The new tests exercised the NAOqi worker in a separate process with a fake SDK. They verified the exact read-only calls, identity decoding, the existing gesture approval gate, invalid endpoints, errors and the timeout.
- The CLI reported a test NAO identity and `movement_enabled: false`. Connection to a lab robot and compatibility with the lab's installed SDK remain unverified. No physical commands ran.

## Expressive Webots motions and gesture previews

- 68 backend tests and the three benchmark metric tests passed. The preview tests exercised the approved gesture allowlist, single active job, cleanup after controller profile changes, and isolation from study playback records. Production TypeScript and Vite built successfully with the existing bundle-size warning.
- The six previews completed in actual Webots R2025a with the official simulated NAO V5. Controller durations were 640 ms for neutral, 1824 ms for joy, 1760 ms for concern, 1216 ms for surprise, 2208 ms for excitement and 1952 ms for sadness. The camera frames changed during all five expressive previews, and the controller checked simulated motion and return to rest.
- A typed conversation with the pinned local Qwen3 model selected excitement, completed the Webots job, and exported `expressive-v2` in JSON and CSV. The 390 px Chromium view fit without horizontal overflow. Observer recognition, real microphone and speaker behavior, and physical NAO were outside this check. Paid API calls were disabled.

## Interactive Webots camera

- 69 backend tests and 22 Chromium tests passed. The TypeScript and production Vite build passed with the existing bundle-size warning. The camera tests cover bounded inputs, invalid fields, camera availability, keyboard controls, reset, persistence across reload and recovery after an update failure.
- Native Webots R2025a provided 640 × 384 frames of the simulated NAO V5. Chromium displayed the front, zoomed and rear views. Three-quarter restored the original framing. The layout fit a 390 px viewport. An approved Joy job completed in 1,824 simulated ms while changing the camera angle.
- An exploratory Webots W3D connection delivered the scene and 61 update frames during a Joy job. Cloud returned HTTP 403 for Cyberbotics renderer assets. The browser-side W3D renderer, the private Codespaces deployment, real microphone and speaker behavior, and physical NAO remain unverified for this change. Paid requests were disabled.

## Windows Docker download recovery

- The Windows log showed the Webots stages completed and Qwen installation failed with HTTP 401 after roughly 16 minutes. Docker Hub reported a 300-second anonymous token lifetime.
- 71 tests passed, including simulated token expiry between model and license downloads and recovery after an HTTP 401. Docker BuildKit checked the full Dockerfile without warnings.
- A fresh Linux install downloaded the pinned runner, weights and license and checked their SHA-256 digests. A second install reused the assets. The downloaded runner generated a reply on loopback. Windows Docker Desktop has yet to complete the updated build. Paid API calls were disabled.

## Motion Studio and live listening

- 77 backend tests and 24 Chromium tests passed. The TypeScript and Vite production build passed with the existing bundle-size warning. Regression checks included failed-frame recovery, transcript review, recognizer fallback, command validation, keyframe persistence and controller-confirmed cancellation.
- Native Webots R2025a reported 40 rotary actuators. Chromium completed a custom two-keyframe clip and all six operator actions. Head turns both took 1,472 simulated ms. Left and right hand raises took 1,760 and 1,728 ms. Left and right knee bends took 1,920 and 1,952 ms. Webots confirmed Stop during a running motion. An injected frame failure retained the image and recovered. The layout fit a 390 px viewport. The webcam check used a virtual Chromium device.
- Across five native Webots replays with instrumented browser speech, Webots start was observed 111, 115, 117, 119 and 121 ms after speech start. These are browser-observed intervals from one Cloud setup. Windows microphone quality, audible synchronization and physical hardware remain unverified.
- PocketSphinx reported 10% WER and 764.18 ms median processing time on the three synthetic English fixtures. Cloud access to the Faster-Whisper model source returned HTTP 403. The optional recognizer selection and fallback are covered by tests. A real Faster-Whisper comparison is pending local model access. Paid APIs remained disabled.

## Arm and hand pose editing

- 78 backend tests and 24 Chromium tests passed. The TypeScript and production Vite build passed with the existing bundle-size warning. Tests cover grouped grip expansion, cross-arm mirroring, saved keyframes after reload and rejection of out-of-range or individually addressed finger values.
- Native Webots R2025a and Chromium created, saved, reloaded and played a two-keyframe clip that combined shoulders, elbows, wrists and both hand grips. Webots completed the clip in 4,224 simulated ms and returned to rest. The six elbow and wrist channels moved by 0.642–0.692 rad for bends and turns, and 0.543–0.544 rad for elbow rotation. Each of the 16 finger actuators reached at least 0.4444 rad. The check used local deterministic mode with paid API requests disabled. Windows playback and physical NAO remain unverified for this change.
- A second native clip moved both arms and both grips simultaneously and completed in 4,000 simulated ms. Interruption on replay returned the controller's settled snapshot with the Stop acknowledgement. The sampled elbows, wrists and grip sensors were within 0.06 rad of rest.

## Linked leg keyframes and saved voice replay

- 80 backend tests and 25 Chromium tests passed. The production TypeScript and Vite build passed with the existing bundle-size warning. The recorded-command regression passed again after the final confirmation and rest-handling refinements.
- Native Webots R2025a and Chromium saved, reloaded and replayed a mixed arm and leg clip in 4,224 simulated ms. The two hips, knees and ankles reached 0.155, 0.320 and 0.165 rad of excursion on each side. The browser sampled 63 stable balance readings, with peak torso tilt around 0.18° and minimum foot load 25.1 N. Stop returned the leg joints to within 0.045 rad of rest.
- A separate simulated floor-drop test removed support during a 4,800 ms leg preview. The controller stopped the clip and returned an error at 3,200 simulated ms. The fault was injected in a disposable local world.
- PocketSphinx transcribed “play my greeting” from a synthetic audio sample captured through Chromium's virtual microphone and MediaRecorder. Studio waited for confirmation, then queued one replay and Webots completed it. Three other synthesized voices produced different transcripts in a separate recognizer probe. Device behavior on the user's Windows microphone and physical NAO remain unverified. Paid API calls were disabled.

## Clickable Webots joint overlay

- 82 backend tests and 26 Chromium tests passed. The TypeScript and Vite production build passed with the existing bundle-size warning. Tests cover camera-frame association, projection bounds, keyboard selection, inspection and slider linking, microphone release on switching to the pose editor, removal during frame loss and recovery.
- Native Webots R2025a and Chromium rendered 13 joint markers. The right wrist's projected position shifted about 5.83 percentage points after the Front preset, and the left wrist shifted 5.17–5.47 points during a custom arm clip in two runs. Selecting the wrist and knee opened their own sensor values and appropriate editor groups. Markers remained aligned inside the image after resizing. A simulated frame outage retained the image and recovered the overlay. The layout fit a 390 px browser viewport. The run used local deterministic mode with paid APIs disabled.
- Windows Docker and physical hardware verification remain pending for this change.

## Reviewed emotion clips

- The backend suite passed 84 tests. It checks preview completion, immutable clip versions after application restart, expression matching, uncertain turns, A/B and named-scenario isolation, and the fallback if foot support changes between queueing and execution. The production frontend build and all 27 Chromium tests passed. The new browser test checks reload, removal, A/B behaviour, and custom playback on an instrumented speech start.
- Native Webots R2025a and Chromium completed distinct reviewed clips in three typed Condition C turns with local Qwen3 enabled. Across the two runs, the clips completed in 1,600–1,632 simulated ms. The explicit correction to Relief used the local adaptation policy. Chromium also recorded the prerecorded exam fixture through MediaRecorder. The offline recognizer returned “i passed my exam,” and that turn selected the same Joy clip as the typed version. CSV and JSON contained the matching clip ID. Paid APIs were disabled.
- Windows microphone capture, audible output, perceived speech-to-motion timing and physical NAO remain outside this verification.

## Indirect surprise and excitement

- The backend suite passed 102 tests. The new cases cover indirect surprise and anticipation, quoted and third-person reports, negation, mixed feelings, explicit correction and A/B/C gesture policies. A conflicting structured model reply cannot override a supported local idiom.
- The production frontend build and all 27 Chromium tests passed. The pinned Qwen3 profile matched 11 of 13 separate synthetic development examples. It kept the third-person anticipation report neutral and clarified the two ambiguous examples.
- The paired full benchmark uses the unchanged 40-case profile, with the comparison and per-case evidence in the change's pull request. Speech events are instrumented. Paid APIs were disabled.

## Emotion Evaluation Studio

- Native Webots R2025a completed the approved Joy and Concern previews from the front and three-quarter views. The 16 versioned rehearsal assets are four-second silent WebM files at 640 × 384. The variants use offline video timing edits of approved recordings.
- The researcher timing pair contained the same 48 decoded video frames in each version. The detected audio waveform onset differed by 600 ms. This verifies the encoded offset. User-device audible playback and perceived synchronization remain unverified.
- Backend verification covered balanced arms, separate camera strata, different responses to named misreadings, persisted reload, duplicate rejection, playback failures, secure study access and the frozen pack checksum. Chromium exercised the complete eight-trial workflow with actual video playback, a reload between guesses, the timing preview and CSV download. The production Studio passed a 390 px layout smoke test using synthetic responses.
- No participant data was collected. The default demo provider remained deterministic, and paid API requests were disabled.

## Laptop multimodal input prototype

- The backend suite passed 118 tests, including bounded visual-cue/voice-energy inputs, text-first policy, neutral clarification for a strong standalone C cue, unchanged A/B and scenario behavior, privacy-safe event storage and CSV/JSON signal exports.
- TypeScript and the production frontend build passed. The existing main 3D bundle-size warning remains. `npm audit --audit-level=low` reported zero vulnerabilities.
- Four Chromium checks passed for local device selection/track cleanup, late camera permission cleanup, face-cue fallback when the on-device runtime cannot load, and blendshape score discrimination. Test media used canvas and generated audio streams; no real laptop camera or microphone was validated.
- The face model and runtime are fetched on first opt-in from pinned public asset URLs; frame inference remains browser-local. The model-enabled real-camera path, device consent/usability, facial cue accuracy, voice-prosody emotion modeling, and participant evaluation remain unverified. Voice RMS is only an acoustic level measurement, not an emotion classifier.
- The complete 34-test browser suite had 28 passes and 6 failures before microphone recording began; those cases require the file-backed virtual microphone, which this runner did not provide. The external model/runtime hosts were also blocked from this environment, so only the explicit model-load fallback—not live face inference—was verified.

## Robot adapter framework

- The focused backend suite passed 64 tests, including adapter metadata, strict registry behavior, the NAOqi movement gate and existing interaction/policy regressions.
- The complete backend suite passed 122 tests with the bundled FFmpeg test binary on `PATH`.
- The frontend production build passed. The 3D bundle remains above 500 kB and retains the existing Vite warning.
- Adapter inventory and stop behavior are exposed through the API. Only the mock adapter executes in the current backend; Webots remains on the simulator router and physical NAO movement remains disabled.

## Windows desktop launcher and local media

- The backend suite passed 113 tests. The NAOqi tests use a fake SDK to check read-only calls, V5 and V6 profile selection, unrecognised or mixed revisions and the physical movement gate.
- The production frontend build passed with the existing bundle-size warning. All 32 Chromium tests passed in a serial run. The media tests check device constraints, webcam switching and release, and cleanup when camera permission arrives after cancellation. They use virtual devices.
- Docker Compose configuration resolved both profiles, loopback-only ports and a named session volume. PowerShell 7 on Linux exercised build and reuse selection, stop, and both readiness URLs using a Docker command shim and real native Webots endpoints. A native Webots run completed six B/C jobs. A saved test session was still readable after restarting on the local Qwen profile, which served a local model reply and rendered the live Studio in Chromium.
- The fresh image build on the Cloud machine failed because the Docker storage ran out of disk space. The desktop CI workflow builds the default image and checks the named volume by recreating the container. Windows Docker Desktop, real microphone and webcam selection, audible output and a physical NAO remain target-device checks. Paid APIs were disabled.

## CPU VM local-model defaults

- Nine launcher tests passed for default and overridden context/thread settings, invalid environment values, CPU-only arguments and reduced batch sizes.
- The full backend suite passed with 131 tests.
- The desktop Docker image built and started successfully. The persisted session remained available after container recreation. The local-model image and Azure VM startup were not run in this environment.

## Thesis draft and evaluation clip playback

- Three focused Chromium tests passed for failed-clip reporting, recovery after a transient media request failure, and guidance when VP9/WebM playback is unsupported.
- The frontend TypeScript check and production Vite build passed. The existing large-bundle warning remains.
- `git diff --check` passed. Actual playback on the user's browser and device remains unverified.

## Evaluation clip packaging and serving diagnostics

- `python -m pytest tests/test_evaluation.py -q`: 6 passed, including byte-range delivery and logged 404 behavior when a frozen clip is missing.
- Three focused Chromium playback tests passed; TypeScript and the production frontend build passed with the existing large-bundle warning.
- All 18 committed WebM clips decoded successfully using the pinned `imageio-ffmpeg` binary.
- Bundled WebM files are frozen assets, not generated by Webots at container startup. Dockerfile and `.dockerignore` include `backend/` and its assets. The Azure container and browser were not available for direct verification.

## Rehearsal MP4 fallback

- The full backend suite passed 132 tests, including MP4 byte ranges and the study-only WebM restriction.
- TypeScript and the production Vite build passed with the existing bundle-size warning. All six evaluation Chromium tests passed. One test forces the WebM request to return invalid video, plays the actual MP4 to completion, saves an answer and verifies the next clip uses MP4.
- FFmpeg decoded all 16 silent H.264 renditions. FFprobe confirmed matching dimensions, frame count, frame rate and duration for each WebM/MP4 pair.
- The Azure deployment and the original failure on the user's browser still require an acceptance check.

## Thesis manuscript and PDF

- Recomputed the three benchmark summaries from their per-case records and verified matching profile hashes and paired-case labels. The reference and paired baseline delivered 24 of 40 intended expressions. The revised policy delivered 30 of 40. Every run recorded 40 completed motions.
- Regenerated the portable LaTeX manuscript and compiled the Overleaf file set with XeLaTeX and Latexmk. The 27-page A4 PDF includes a populated table of contents, two figures, references, and appendices. Reviewed the cover, architecture figure, and paired-results chart in the compiled output.

- Recompiled the updated Overleaf ZIP from independent extractions with pdfLaTeX and XeLaTeX. Both produced a 27-page PDF with the benchmark figures, results, and appendices.

## Azure gesture rehearsal evidence and thesis update

- Recomputed the manuscript table from the supplied rehearsal CSV. One run recorded an initial playback failure. A separate run saved 16 labels across eight completed trials, with 6/8 matches at stage one and 5/8 at stage two. The export does not identify the codec.
- Regenerated the Overleaf body and compiled it with the default pdfLaTeX toolchain via Latexmk. The 29-page A4 PDF includes Section 5.5 and its results table in the compiled output.

## Second Azure gesture rehearsal export

- Verified that the second CSV repeats all nine previously reported rows and adds eight trials under the same stimulus manifest. The combined export contains 16 complete paired trials and one separate failure. The first and second labels match the intended emotion in 12/16 and 11/16 trials respectively.
- Regenerated the Overleaf source and compiled the 29-page A4 PDF via pdfLaTeX. Confirmed the combined results table in the compiled output and checked the Overleaf ZIP.

## Thesis literature review

- Checked all 21 numbered references against the manuscript's in-text citations and confirmed there are no verification placeholders. Checked the newly added benchmark and model citations against publisher-maintained proceedings records or author-maintained citations. Consulted the Rigat thesis directly for its study design and numerical results. Direct publisher access for some legacy references was unavailable.
- Regenerated the portable Overleaf body and compiled it with pdfLaTeX via Latexmk. Verified the new research-gap section and its synthesis table in the 31-page A4 PDF, and checked the Overleaf ZIP.

## In-depth literature review

- Checked that the 46 bibliography entries and the chapter's numbered citations match exactly. The six substantive sections use 7–9 sources apiece and each ends by relating the evidence gap to EMORA. Verified 35 DOI links are listed and 10 works are dated 2025 or 2026. No citation placeholders remain.
- Recorded the basis for citation verification in `thesis/REFERENCES.md`. This distinguishes publisher catalogue and abstract checks, author-maintained records, full-thesis reading, and secondary corroboration. Some legacy publisher pages were unavailable.
- Regenerated the portable Overleaf body and compiled it with both pdfLaTeX and XeLaTeX via Latexmk. Both produced a 37-page A4 PDF. Checked the six gap statements and the existing rehearsal results in the compiled output and tested the Overleaf ZIP.

## Critical synthesis and reusable thesis bibliography

- Counted approximately 4,400 Chapter 2 prose words after expanding the six thematic sections. The additions compare study designs and outcomes and explain what the proposed fixed-alternate comparison can identify.
- Parsed the companion BibTeX library with Pandoc. Its 46 unique works, 35 DOIs and 45 URLs match the numbered reference list. A standalone BibTeX build using `plain.bst` rendered all 46 records.
- Compiled the full thesis with pdfLaTeX and XeLaTeX. Both produced a 41-page A4 PDF. Checked that all six gap statements and the previous rehearsal results appear in the compiled thesis and tested the Overleaf archive with the bibliography included.

## Silent-gesture observer protocol preparation

- Ran the focused evaluation backend suite with paid API calls disabled. All six tests passed with the existing Starlette/AnyIO warning.
- Matched all 16 bundled rehearsal WebM files against the manifest and inspected them with FFprobe. Each is a silent four-second VP9 clip. There are two initial clips per intended emotion and camera view. These checks cover development assets. The frozen participant pack requires independent calibration and target-device acceptance.

## Full technical thesis manuscript

- Recomputed the paired case transitions, the breakdown of expected and additional clarification or repair events, and the reported response medians from the archived benchmark records. Recomputed the browser acceptance results from the supplied private export, including the three eligible named misreadings and the absence of an eligible strategy pair.
- Verified all 46 literature citation numbers remain represented. Compiled with pdfLaTeX and XeLaTeX and checked the participant-study status, benchmark results, and validity limitations in the 44-page A4 output. Tested the Overleaf archive with the supporting public benchmark artifacts and draft protocols.

## Study-mode inference and turn-level telemetry

- PR #32 passed 138 backend tests, the production build and 37 Chromium tests. The GitHub Desktop workflow also passed Linux Docker startup and session recovery. [Studio CI](https://github.com/hussnaingujjar733/emora-nao/actions/runs/52095748084) · [Desktop CI](https://github.com/hussnaingujjar733/emora-nao/actions/runs/52095748091)
- A native Webots `exam-repair-v1` Condition C run confirmed three motion completions and exported `playback_runs=3` with three timed completions. A local-Qwen `mixed-news-v1` B/C comparison invoked `qwen3-0.6b-q4_k_m` on all four study turns. Mean backend times were 6,678.69 ms in B and 5,701.65 ms in C. A separate text-only C smoke turn, “I'm feeling tense,” triggered `ambiguous_self_report`.
- Tests cover duplicate delivery, playback and participant metadata persistence, study failure handling, scenario warnings, timing labels and empty-transcription logging. The software runs used synthetic inputs with paid APIs disabled. They provide no target-device microphone, participant or physical NAO acceptance evidence.
- Re-ran the published B/C runbook command with the local Qwen profile and a disposable SQLite database. Both CSV rows show study mode, the synthetic participant code, condition order, scenario version and successful model invocation. The text-only run exported zero playback deliveries as expected.

## Study-by-default dialogue and demo opt-in

- The full backend suite passed 142 tests. Deterministic API tests use the explicit demo marker and request mode. Study tests cover missing providers, the participant/demo conflict, failed inference across restart, and a three-turn Webots playback export.
- A native Webots and local Qwen smoke run with demo disabled used synthetic participant `TEST01` and the existing mixed-news scenario. Its Condition C CSV row reported study mode, `llm_invoked=True`, two completed playback turns and one clarification. The first combined smoke attempt exceeded the five-second client timeout. The retry allowed the provider's full request budget and passed.
- Production TypeScript and Vite built successfully during the local browser run. Docker Compose resolves to `webots-local-model` with demo and paid APIs disabled by default, and to `webots` when the test invocation explicitly selects the demo profile.

## Manual A/B/C dialogue acceptance

The operator supplied three study-mode comparisons. The Exam repair re-upload matches the previously reported three session records. Deduplication by session ID yields nine study-mode sessions and 45 turns. B and C report local inference with `qwen3-0.6b-q4_k_m` in all three scenarios.

| Scenario | Turns | A playback | B playback | C playback | C clarifications | C repairs |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `exam-repair-v1` | 9 | 2/3 | 3/3 | 3/3 | 0 | 1 |
| `mixed-news-v1` | 6 | 2/2 | 2/2 | 2/2 | 1 | 1 |
| `emotion-coverage-v1` | 30 | 10/10 | 10/10 | 10/10 | 1 | 1 |
| Total | 45 | 14/15 | 15/15 | 15/15 | 2 | 3 |

A and B recorded zero clarifications and repairs. All 44 completed playback turns had end-to-end timing samples. The comparison summary records a completion for qualifying audio or motion playback and gives no reason for the missing A completion. Participant codes and assigned condition orders are blank. This is manual software acceptance evidence. The exports leave expression accuracy, microphone input, audible speech, synchrony and physical NAO behaviour unverified. [Scenario timing table](thesis/THESIS_DRAFT.md#56-operator-run-abc-dialogue-comparisons)

The separately supplied Exam repair demo recorded nine turns, one C repair, zero clarifications, zero model invocations and zero recorded playback completions. It is excluded from all study-mode totals. Only aggregate values are published.

## Silent-gesture participant roster

- The backend suite passed 143 tests with paid APIs disabled. The roster tests cover study consent confirmation, mismatched invitations, atomic session creation, resume after app restart, four trials per strategy, scoped media access, invitation replacement, withdrawal and participant-code exports. All responses were synthetic.
- The TypeScript and Vite production build passed with the existing bundle-size warning. The desktop Compose configuration validated.
- Chromium passed the eight-trial participant rehearsal with an invalid-code check, native WebM playback, reload, an injected second-clip HTTP failure, completion, reopening and a coded CSV download. The existing microphone fixture regression also passed when rerun with the CI FFmpeg binary. These tests used synthetic responses and a virtual microphone.
