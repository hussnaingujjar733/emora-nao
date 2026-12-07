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

1. Wait for **Virtual controller connected** beneath the browser robot. Start **C · Adaptive** with **Exam result and repair**.
2. Send the first prompt and click **Play in Webots**. Verify that NAO lifts its arms, returns to rest and the Studio reports **completed** with simulated milliseconds.
3. Load and send the other two prompts. Play each turn in Webots. Expect `CONCERN_01`, then `JOY_01` following the correction.
4. Repeat the rehearsal in B. The three gestures should be `NEUTRAL_01`. Complete A as well to unlock comparison CSV and JSON. Look for `mode: webots` in detailed JSON or the session CSV.
5. For microphone and audible playback, follow [BROWSER_ACCEPTANCE.md](../BROWSER_ACCEPTANCE.md). Browser audio and **Play in Webots** are separate controls. Simulator measurements use Webots time.

Codespaces can still run the browser-only demo. Use the local launcher for the desktop Webots window.

## Automated simulator check

With a running simulator and a disposable EMORA database:

```sh
python simulation/smoke.py --api http://127.0.0.1:8765
```

This runs both B and C, waits for all six Webots jobs, and verifies persisted timing and repair records. It makes no paid calls.
