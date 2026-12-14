# EMORA with Webots NAO

The simulator uses the Cyberbotics NAO V5 model in Webots R2025a. The browser selects a gesture from an existing recorded turn. Webots reports completion only after simulated joint sensors show the intended movement and a return to the resting pose. Three clips are available: NEUTRAL_01, JOY_01 and CONCERN_01. The browser avatar and its playback remain available.

## Start the final test

Install Python 3.12, Node.js 22 or later, and [Webots R2025a](https://github.com/cyberbotics/webots/releases/tag/R2025a) on the same desktop computer. FFmpeg is needed for microphone transcription. Run from the repository root.

Windows PowerShell:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
npm --prefix frontend ci
.\.venv312\Scripts\python.exe simulation/launch.py --webots "C:\Program Files\Webots\msys64\mingw64\bin\webots.exe"
```

Use the actual Webots executable path if it differs. On Linux and macOS, with Webots on PATH:

```sh
python3.12 -m venv .venv312
.venv312/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci
.venv312/bin/python simulation/launch.py
```

The launcher opens Webots and the Studio at `http://localhost:3000` with paid dialogue disabled. If Webots pauses, click its real-time Run control. On first opening the world, Webots may retrieve its versioned NAO assets. The launcher expects ports 3000 and 8765 to be free and stops the processes it started when closed.

First, use **Check my setup** to run the microphone, speech and Webots device checks. Confirm what you actually hear and see, then download the setup report if needed.

1. Wait for **Virtual controller connected** beneath the browser robot. Start **C · Adaptive** with **Mixed news and clarification**.
2. Send the first prompt and click **Speak and move in Webots**. Listen for the clarification. The browser requests the neutral gesture when it receives the speech-start event.
3. Load and send the correction prompt. Use the same button. Listen for the acknowledgement and watch NAO perform `JOY_01` and return to rest.
4. Repeat in B. Both turns should use `NEUTRAL_01` and the response should remain neutral. Complete A as well to unlock comparison CSV and JSON.
5. Export the session. The browser's `speech_webots` row records speech and observed gesture events using the browser clock. The controller's `webots` row records the time from queuing to controller acknowledgement and the gesture duration in simulated milliseconds. Its `speech_run_id` identifies the browser row. Polling, network delays and audio device latency affect perceived timing.
6. For microphone and audible playback, follow [BROWSER_ACCEPTANCE.md](../BROWSER_ACCEPTANCE.md). **Play in Webots** runs motion only. Stopping combined playback stops the browser audio and monitoring. A gesture already queued may complete its short return-to-rest clip.

The local launcher also serves the fixed Webots camera in Studio. See [the hosting guide](../HOSTING.md) to run the full Studio and simulator from one managed URL.

## Automated simulator check

With a running simulator and a disposable EMORA database:

```sh
python simulation/smoke.py --api http://127.0.0.1:8765
```

This runs both B and C, waits for all six Webots jobs, and verifies persisted timing and repair records. It makes no paid calls.

## Webots motion profiles

The controller selects `expressive-v2` by default. It runs fixed timed poses for joy, concern, surprise, excitement and sadness. Neutral holds the rest pose. The controller checks that the moving simulated joints reached a portion of the intended excursion and that all controlled joints returned to rest. **Preview NAO gestures** queues one approved clip at a time and leaves research sessions unchanged.

For the gesture timings used by the earlier emotion benchmark and B/C pilot, select `baseline-v1` when you start the launcher. In an existing Codespace, stop the running `emora-nao-live` Docker container first, then launch it with the profile:

```sh
EMORA_WEBOTS_MOTION_PROFILE=baseline-v1 bash .devcontainer/live-nao/start.sh
```

Set the same environment variable before the native Python launcher, or pass it as a Docker runtime environment variable. Webots playback exports record the motion profile. The profile applies to the simulated controller for the entire run.
