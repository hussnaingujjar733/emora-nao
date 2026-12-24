# EMORA-NAO 2.0

A browser-based research platform in development for uncertainty-aware emotional adaptation and conversational repair. The current studio supports text and voice dialogue with an original generic 3D humanoid, a mock robot adapter, and per-session SQLite telemetry.

## Start the Windows desktop launcher

1. Start Docker Desktop with Linux containers enabled.
2. Double-click **Start EMORA Studio.cmd** in the repository folder. The first launch builds the Webots image. The launcher waits for the live NAO camera and opens [Studio on this PC](http://127.0.0.1:7860/).
3. Open **Microphone and camera** in **Live interaction** to select your laptop or USB devices. **Show my camera** opens a local preview. Closing the controls stops the camera.

The launcher binds to localhost and saves session records in its Docker volume. It uses deterministic dialogue by default. From a PowerShell terminal in the repository folder:

```powershell
# Optional local Qwen model. The first build also downloads the model.
& '.\Start EMORA Studio.cmd' -LocalModel
# Rebuild after a source update. Add -LocalModel to rebuild that profile.
& '.\Start EMORA Studio.cmd' -Rebuild
# Use a different local port if 7860 is occupied.
& '.\Start EMORA Studio.cmd' -Port 7861
# Stop the desktop container and retain saved sessions.
& '.\Start EMORA Studio.cmd' -Stop
```

Use the [Windows device checklist](BROWSER_ACCEPTANCE.md#windows-desktop-launcher) on the target laptop. For physical lab setup, use the [NAOqi identity check](hardware/README.md).

In **Microphone and camera**, enable **Use local expression cues** while the webcam preview is on. The first use downloads a pinned MediaPipe runtime and face-landmarker model; subsequent inference runs in the browser. Camera frames are never sent to the API or saved. Only a provisional expression label and blendshape score may accompany a turn. The label is a heuristic expression cue, not a calibrated emotion probability or a reliable reading of a person's feelings. A strong cue can prompt a neutral clarification in standalone Condition C only when text has no clear emotional statement; it never overrides explicit text, changes Conditions A/B or versioned scenarios, or triggers a gesture.

## Start the studio

Use Python 3.12 and Node.js 22 or later. Install FFmpeg and put it on PATH to enable transcription. Run these commands from the repository root.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci
.venv/bin/python -m uvicorn backend.main:create_app --factory --port 8765
```

In a second terminal:

```sh
npm --prefix frontend run dev
```

Open port 3000 in your local browser or through a private Cloud preview. Vite proxies same-origin API requests to port 8765. The backend exposes OpenAPI documentation at `/docs` on port 8765. `EMORA_DB` selects a writable SQLite file, and defaults to `data/emora.sqlite3`.

Send these three messages in the same browser session:

1. **I passed my exam!** Expect joy, `JOY_01`, and an executed mock event.
2. **I failed my exam.** Expect user sadness, robot concern, and `CONCERN_01`.
3. **Actually, I’m relieved!** Expect a sadness-to-relief repair and the robot's `JOY_01` gesture.

Try “Great, I failed my exam again” to see a clarification. “Read reply” plays browser speech when a voice is available and starts the approved visual gesture on the speech start event. “Stop audio” cancels both. Starting a recording or sending a new turn interrupts playback.

## Voice capture

Open the studio on localhost or HTTPS. Choose **Record voice**, grant permission, and choose **Stop recording**. Review or edit the English transcript before pressing **Send**. Cancelling discards the recording or pending transcript. The browser stops capture after 19 seconds. The API accepts up to 20 seconds and 2 MiB per recording.

FFmpeg decodes supported recordings in memory. PocketSphinx uses the English model bundled with its Python package and needs no external API. The studio shows the latest processing latency and browser playback timeline. Completed, interrupted and failed playback runs are sent to the session's SQLite record. Exports are available through the dashboard after the first turn. Transcription timing is client-reported when a transcript is sent with a turn. Raw audio and transcripts are excluded from research exports. Direct navigation away can lose an in-flight browser measurement.

The transcription response also includes normalized RMS voice energy for the recorded utterance. It is a basic acoustic level measurement, not an emotion label. Only this scalar and any opted-in webcam cue are retained with the interaction; raw audio and video are not stored.

Use the [real-browser acceptance checklist](BROWSER_ACCEPTANCE.md) to verify device behavior.

Choose **Start hands-free** in a conversation to send and read one turn at a time. Speak in English and pause briefly to send the turn. The microphone closes during the reply and reopens after playback. **Stop audio** interrupts the current reply. **Stop hands-free** ends automatic capture and playback, while an already submitted turn can still finish as text. If the browser tab goes into the background, hands-free stops. Manual recording remains available for reviewing a transcript before sending it.

Choose **Review spoken turns** before starting hands-free if you want to check each transcript. The microphone stays off during review. Edit and send the transcript to get a spoken reply, or discard it and resume listening.

A native installation can use an existing local Faster-Whisper model snapshot. Install `requirements-whisper.txt`, set `EMORA_WHISPER_MODEL_DIR` to the snapshot directory containing `model.bin` and restart the backend. The API reports the recognizer used. PocketSphinx is the default and handles requests when the optional engine is unavailable. The Docker profiles include PocketSphinx.

### Offline recognizer benchmark

Run `python -m backend.speech_benchmark tests/fixtures/english.json` for the PocketSphinx baseline. For a side-by-side run, install the optional `requirements-whisper.txt` and add `--whisper-model /path/to/local/faster-whisper-tiny.en` with a trusted local Systran model snapshot. The runner computes normalized word error rate with JiWER and compares repeated CPU recognition times using decoded audio shared by both engines. Decoder I/O and Faster-Whisper model load are outside the timed region. The three synthetic clips are a smoke corpus and cannot estimate real-speech accuracy.

## Model configuration

The default mode makes no paid calls. Select a session condition before sending the first turn. A uses scripted neutral replies. B and C use the same OpenAI snapshot when enabled. B stays neutral; C requests provisional emotional interpretation and applies local clarification and repair rules. In demo mode B and C use deterministic responses. Start a new session to change condition.

Explicitly authorize any paid requests before setting `EMORA_ENABLE_PAID_API=1`. Set `EMORA_OPENAI_MODEL` to `gpt-4.1-mini-2025-04-14` or `gpt-4o-mini-2024-07-18` and inject `OPENAI_API_KEY` securely. These identifiers appear in OpenAI's published SDK model catalog. Availability for the account and Responses API behavior still require a separately authorized live check. Optional `EMORA_INPUT_USD_PER_MILLION` and `EMORA_OUTPUT_USD_PER_MILLION` supply unit prices for estimates. Each model turn uses one bounded request, without automatic retries. Keep this mode on a trusted instance because public abuse controls and a hard monetary quota are pending.

### Real model inference without paid API calls

Run the optional `webots-local-model` Docker target on a Linux x86-64 Docker machine or in a personal Codespace with sufficient available quota. It runs Qwen3 0.6B CPU inference, the Webots NAO V5 and Studio in one container. The model endpoint binds only to loopback. The build downloads about 0.5 GB of pinned weights and runner files in addition to the Webots image. Use at least two CPU cores for interactive testing. The local runner defaults to a 2048-token context, two CPU threads, 128-token batch and 64-token micro-batch. Override the context and thread count with `EMORA_LLM_CTX_SIZE` and `EMORA_LLM_THREADS`; on a memory-constrained VM, try context 1024 if the default still fails to start.

```sh
docker build --platform linux/amd64 --build-arg EMORA_BUILD_TARGET=webots-local-model -t emora-nao-local . && \
  docker run --rm -p 7860:7860 emora-nao-local
```

Open `http://localhost:7860` or use the Codespaces instructions below. Look for **LOCAL MODEL ENABLED** and **Live Webots camera**, then start a conversation in B or C and choose **Start hands-free** to talk. The same model receives neutral instructions in B and provisional-affect instructions in C. The existing clarification, correction and approved-gesture policies still apply. The model card in session metrics shows the model identifier, timing and token counts. The reference comparison continues to use fixed deterministic replies so runs can be compared reliably.

For a native Linux Webots installation, run `python simulation/install_local_model.py` once. The installer will print the two paths to pass to `python simulation/launch.py --local-model MODEL_PATH --llama-server RUNNER_PATH`. An existing `llama-server` listening on loopback can also be used by setting `EMORA_LOCAL_MODEL_PORT` and `EMORA_LOCAL_MODEL_ID` to its port and model alias. The adapter verifies the alias and validates each structured response. Failed inference falls back to local rules.

The local model is a small research pilot. Compare its outputs and latency on representative prompts before using them as thesis evidence. The lightweight Render Free image retains its deterministic provider.

### Launch live NAO in Codespaces

- **New Codespace.** On the [Studio development branch](https://github.com/hussnaingujjar733/emora-nao/tree/develop/emora-studio), choose **Code → Codespaces → ⋯ → New with options**. Choose **EMORA Studio · Live NAO** as the dev container configuration and check your available Codespaces quota before creating it. The first launch builds the Webots and local Qwen3 image.
- **Existing Codespace.** Update the development branch and run `bash .devcontainer/live-nao/start.sh` from the repository root. If the launcher already has a running container, it checks that instance. To rebuild after updating the code, stop it with `docker stop emora-nao-live` and rerun the launcher.

Open **Ports → 7860 → Open in Browser**. Keep the port private for personal use. If it is missing, choose **Forward a Port** and enter `7860`. The launcher prints a ready message after the simulator responds.

Confirm **Live Webots camera** appears. In a new Condition C session, send **I passed my exam!** and check for the approved `JOY_01` job to complete. For microphone permission, audible playback and perceived synchronization, use the [device checklist](BROWSER_ACCEPTANCE.md).

Use **Front**, **Three-quarter** or **Close-up** to frame the simulated NAO, or adjust **Orbit angle**, **Tilt** and **Zoom**. These controls move the shared camera in the running Webots world. Select **Three-quarter** to restore the original camera before a study rehearsal. The desktop workspace provides the full Webots editor. [Simulator guide](simulation/README.md)

### Motion Studio

Open **Motion Studio** while the expressive Webots controller is connected. The joint inspector lists the simulated motors and displays measured angles where Webots exposes a position sensor. The pose timeline edits the head and both arms with up to four keyframes, a configurable duration, mirroring and reset. Choose **Left arm** or **Right arm** to adjust the shoulder, elbow, wrist and grouped hand grip within the preview range. A keyframe retains adjustments from all joint groups. Save custom clips in the current browser and preview them beside the live NAO camera.

To use a clip in conversation, choose **Save clip**, complete **Preview in Webots**, then pick **Joy**, **Concern**, or **Relief** under **Live Condition C clips** and click **Assign clip**. Return to **Live interaction** and send a typed or recorded turn in **C · Adaptive**. A clear matching turn plays that reviewed clip, and the Webots playback status shows its name. Assignments are saved in the current browser and reference clip versions stored in the Studio's SQLite database. A/B and named research scenarios retain their fixed gesture policies.

The **Joint markers** overlay lets you select the head, shoulders, elbows, wrists, hips, knees and ankles on the live NAO image. Select a marker to see that joint's measured angle, target and travel limits and open its corresponding pose-slider group. The marker positions follow the simulated robot and camera. Use the joint inspector for joints outside the current view.

Choose **Legs** to add paired hip, knee and ankle pitch to a keyframe. Start with **Knee bend**, then fine-tune the linked hip and ankle offsets. The live panel reports torso tilt and each foot's load. Leg playback requires support under both feet and checks balance again during motion and return to rest. A support failure interrupts the preview.


**Voice commands** accepts typed or recorded instructions such as “turn your head left,” “raise your right hand,” and “bend your left knee a little.” Review the recorded transcript and choose **Move NAO**, or explicitly select **Run recognized commands**. The optional webcam preview stays in the browser. **Stop motion** requests cancellation and shows when the controller has returned to rest. Operator previews use Webots and run outside the A/B/C comparison.

To replay a named clip, save it in the current browser and record or type “play my greeting” for a clip named **Greeting**. Review the matched clip and choose **Confirm playback**. Saved clips always wait for confirmation, including when recognized commands run automatically.

## Tests

```sh
.venv/bin/python -m pytest -q
npm --prefix frontend run build
cd frontend
npx playwright install chromium
PATH="../.venv/bin:$PATH" npx playwright test
```

Set `CHROMIUM_PATH` to an installed Chromium executable to use it instead of downloading a browser. Stop existing development servers before Playwright starts its own.

## Structure

`backend/` contains the API, affect policy, provider adapters, allowlisted gestures, mock robot and SQLite store. `frontend/` contains the React studio, React Three Fiber model and Playwright check. `tests/` verifies the API and policies with an isolated database and mocked OpenAI transport. See [status](STATUS.md) and [test results](TEST_RESULTS.md) for verified scope.

For future deployment, serve the built frontend and reverse proxy `/api` over the same HTTPS origin. Give the API a persistent writable database volume, supply secrets through the host, and use `/api/health` for probes. Add authentication, rate limiting, data retention and separate study consent before broader access. The Vite server is for development.

## Experiment Studio rehearsal

Select **Emotion coverage and repair** to rehearse emotion recognition, the corresponding robot expression, and clarification and repair in a versioned scenario. The session CSV includes user emotion, previous emotion, robot expression and gesture ID. The original exam rehearsal retains its original affect labels.

Select a versioned scenario and start A, B or C. The first fixed prompt is loaded for you. Send it, then use **Load next prompt** and send each remaining prompt. Use **Read reply** after a turn if you want to measure speech alongside the visual gesture. Repeat with the same scenario in the other two conditions.

Use **Run all conditions** for a text-only reference comparison. It sends the same versioned prompts to separate A, B and C sessions, saves each completed run and opens the comparison with CSV and JSON exports. **Stop reference run** interrupts the current request and keeps completed runs available. The open conversation stays separate from the reference run.

Completed run IDs are kept in this browser (up to 25 per scenario and condition). The selected runs can be compared side-by-side, with a CSV summary or detailed JSON containing turn and playback timings. The server stores pseudonymous events in SQLite. Clearing browser storage removes the on-screen history index. These rehearsals always use the local demo dialogue and are intended for workflow testing.

## Emotion Evaluation Studio

Choose **Emotion Evaluation** in the Studio navigation. Play frozen native Webots clips in two-stage blind trials and review fixed versus confusion-aware alternate gestures in the researcher view. The built-in pack is a rehearsal with illustrative mappings. It runs from recorded clips when a live simulator is unavailable. See the [gesture repair workflow](thesis/GESTURE_REPAIR_STUDY.md) for reproduction, exports, approved study configuration and the separate audio timing preview.

## Simulated NAO

The [Webots guide](simulation/README.md) contains the local launcher and a B/C acceptance checklist for the virtual NAO V5. Webots results are included in the exported session timeline.

Use **Preview NAO gestures** below the camera to see the approved motions without sending a message. **Enlarge robot** gives the camera more space. The default motion profile is `expressive-v2`. For the earlier benchmark profile, see the [simulator guide](simulation/README.md#webots-motion-profiles).

With the live Webots camera selected, sending a turn queues its approved clip in the simulator. **Read reply** coordinates the local voice and the supported Webots clip. Use **Show browser avatar** to select browser animation.

## Physical NAO lab handoff

Use the [read-only NAOqi probe](hardware/README.md) to verify a physical robot's identity on the authorized lab network and look up an EMORA gesture ID for the handoff.

## Repeatable B/C software pilot

With the local Webots launcher running, execute `npm --prefix frontend run pilot`. The runner checks the registered text against the versioned profile, runs both scenarios in both B/C orders and saves a Markdown report plus detailed JSON. Set `CHROMIUM_PATH` to an installed Chromium executable or install the Playwright browser first. See the [pilot runbook](thesis/PILOT_RUNBOOK.md) for reproduction and later live-study gates.

## Emotion benchmark

Run the 40-case research benchmark against a local Studio with Webots and the pinned Qwen3 model. It drives Condition C through the browser, verifies the linked simulator playback, and exports labels, confusion matrices and timing. See the [benchmark guide](thesis/EMOTION_BENCHMARK.md) for reproduction and interpretation.

## Check your device

Launch the local Studio with Webots for a complete device check. Select **Check my setup**, allow microphone access and say “I passed my exam!” when recording starts. The check stops after a short recording, compares the phrase, and starts the test reply and the Webots gesture. If the browser blocks automatic speech, select **Play test again**. If microphone access is denied, **Continue with playback** lets you test the remaining devices.

The check shows browser speech events and Webots acknowledgements separately from your audible speech and motion confirmations. **Download setup report** saves the results without your audio or transcript. The fixed diagnostic turn has its own demo session and stays out of research comparisons.

## Host the public demo

Use the Docker image to serve the built Studio and API from one origin. The [hosting guide](HOSTING.md) covers the Render Free browser avatar setup and the optional full Webots setup for Render and Hugging Face Docker Spaces.
