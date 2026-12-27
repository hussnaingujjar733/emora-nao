# EMORA-NAO 2.0

EMORA-NAO is an MSc research prototype for emotional expression and conversational repair with a simulated NAO V5. Research Studio combines text and voice interaction, a live Webots camera, reviewed robot gestures, and reproducible evaluation workflows.

- **Live interaction** uses offline English transcription and browser speech playback. Study mode is the default. Demo mode is opt-in via `EMORA_ALLOW_DEMO=1` plus an explicit `mode: "demo"` request. Participant sessions always use study mode. In adaptive mode, a reviewed policy maps the current interpretation to an approved gesture.
- **Motion Studio** lets operators author and preview simulated gestures. The physical NAO integration currently supports a read-only identity check. [Hardware guide](hardware/README.md)
- **Research Studio** provides versioned A/B/C demo comparisons, API-driven B/C study sessions with a configured model, and a separate silent-gesture evaluation. Session and comparison exports include model and playback telemetry. [Live-study runbook](thesis/PILOT_RUNBOOK.md#local-qwen-study-smoke-test) · [Silent-gesture workflow](thesis/GESTURE_REPAIR_STUDY.md)

## Quick start

### Windows

Start Docker Desktop in Linux container mode. Double-click **Start EMORA Studio.cmd** in the repository folder. The first launch builds the Webots image. Studio opens at [localhost:7860](http://127.0.0.1:7860/) after the controller and camera are ready.

In **Live interaction**, use **Microphone and camera** to select a built-in or USB device. Use **Check my setup** to test a recording, audible playback and Webots motion. [Windows acceptance checklist](BROWSER_ACCEPTANCE.md#windows-desktop-launcher)

### Linux or Azure VM

Use an x86-64 Ubuntu or Debian VM with Docker Engine and the Docker Compose plugin. On the VM, clone the repo and run:

```bash
git clone https://github.com/hussnaingujjar733/emora-nao.git
cd emora-nao
docker compose -f compose.desktop.yml up -d --build --wait --wait-timeout 180
curl -fsS http://127.0.0.1:7860/api/health
curl -fsS http://127.0.0.1:7860/api/simulator/ready
```

The first endpoint reports the dialogue provider. The second requires both a connected Webots controller and a current camera frame. The default profile runs local Qwen, binds only to VM loopback, and stores sessions in a named Docker volume. Paid API calls are disabled.

For **private access to an Azure VM**, run this from your own computer while the VM is up. Replace `azureuser` and `VM_HOST` with the VM login and hostname.

```bash
ssh -N -L 7860:127.0.0.1:7860 azureuser@VM_HOST
```

While the tunnel is open, visit [localhost:7860](http://127.0.0.1:7860/) in your browser. For an HTTPS deployment, use a reverse proxy on the VM that forwards the full Studio and API to `127.0.0.1:7860`. Allow only the required proxy ports in Azure and restrict access for research sessions. Keep port `7860` private. [Other hosting options](HOSTING.md)

## Study mode setup

On Windows, launch **Start EMORA Studio.cmd** or run it with `-LocalModel` in PowerShell. On Linux or the VM, use:

```bash
EMORA_ALLOW_DEMO=0 EMORA_DESKTOP_TARGET=webots-local-model docker compose -f compose.desktop.yml up -d --build --wait --wait-timeout 180
```

The first build downloads the pinned Qwen3 0.6B model and llama.cpp runtime. This profile needs more memory and disk than the deterministic profile and uses the same session volume. Check `/api/health` for `local_model`. The container configures the loopback model automatically and keeps `EMORA_ENABLE_PAID_API=0`. For an unmanaged llama.cpp server, set `EMORA_LOCAL_MODEL_PORT` to its loopback port and `EMORA_LOCAL_MODEL_ID` to its served model alias. A configured provider is required before a study starts. Failed B/C inference returns HTTP 502 and saves a failed-session record instead of a successful turn. A new session is required after a recorded failure.

For an explicitly opted-in software demo, use `EMORA_ALLOW_DEMO=1 EMORA_DESKTOP_TARGET=webots docker compose -f compose.desktop.yml up -d --build`. The demo UI sends `mode: "demo"` and shows a red warning. Explicit demo with a participant code returns HTTP 400. A demo request while the server gate is off returns HTTP 403.

## Demo and study runs

- **Demo.** In **Experiment Studio**, **Run all conditions** sends the scenario prompts as text with deterministic replies. Its comparison has zero completed playback turns unless playback was delivered for those same sessions. To rehearse motion, start each condition individually and use the live Webots viewport. Export after the controller reports completion.
- **Live-dialogue study.** Start each B/C session through the API with `mode: "study"` and the configured local Qwen profile. Optional pseudonymous participant codes default the run to study mode. Study B/C fail if model inference is unavailable or invalid. Use the same frozen model, scenario and participant order for the paired comparison. [Commands and export fields](thesis/PILOT_RUNBOOK.md#local-qwen-study-smoke-test)
- **Silent-gesture evaluation.** Open **Emotion Evaluation** for standalone playback of prerecorded clips. The researcher can issue private invitations for `P01` through `P10` and monitor completed trials. Participants start or resume their own eight-trial session. This workflow has separate study settings, calibration and exports. [Participant setup](thesis/GESTURE_REPAIR_STUDY.md#participant-roster) · [Observer protocol](thesis/GESTURE_OBSERVER_PROTOCOL.md)

In comparison exports, `playback_runs` is the number of turns with a confirmed delivery. Backend response time and time to first playback completion are separate measurements. Active participant sessions require an approved private deployment and consent procedures.

## Development and tests

Install Python 3.12, Node.js 22 or later, and FFmpeg. From the repository root:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci
mkdir -p data
.venv/bin/python -m uvicorn backend.main:create_app --factory --port 8765
```

For a standalone study backend, configure the loopback provider as above before starting Uvicorn. For an explicit demo smoke test, set `EMORA_ALLOW_DEMO=1` on Uvicorn. In a second terminal, run `npm --prefix frontend run dev` and open [localhost:3000](http://127.0.0.1:3000/). Stop the development servers before running the browser suite.

```bash
.venv/bin/python -m pytest -q
npm --prefix frontend run build
cd frontend
npx playwright install chromium
PATH="../.venv/bin:$PATH" npx playwright test --workers=1
```

| Directory | Contents |
| --- | --- |
| `backend/` | FastAPI, dialogue and affect policy, gesture registry, and SQLite telemetry |
| `frontend/` | React Studio, browser media controls, and Playwright tests |
| `simulation/` | Webots launcher, world, controllers, and reproducible media capture |
| `hardware/` | Read-only NAOqi probe and lab handoff |
| `thesis/` | Research protocols, benchmark guides, and manuscript draft |

## Research and verification

- [Project status](STATUS.md) and [test evidence](TEST_RESULTS.md) record verified features and device checks still pending.
- [Webots and Motion Studio](simulation/README.md) covers simulator setup and approved motion previews.
- [Gesture evaluation](thesis/GESTURE_REPAIR_STUDY.md), [B/C software pilot](thesis/PILOT_RUNBOOK.md), and [emotion benchmark](thesis/EMOTION_BENCHMARK.md) describe reproducible research workflows.
- [Thesis manuscript](thesis/THESIS_DRAFT.md) and [Overleaf project](thesis/overleaf/README.md) contain the manuscript and LaTeX setup.
- [Manual A/B/C dialogue acceptance](TEST_RESULTS.md#manual-abc-dialogue-acceptance) records local-model, clarification, repair and playback results across three scenarios.

The bundled evaluation pack uses prerecorded Webots clips and illustrative repair mappings. Participant evaluation requires an independently calibrated pack, an approved protocol, and a private deployment. Webcam frames stay in the browser. Microphone recordings are sent to the configured Studio server for transcription. Raw recordings and transcripts are excluded from research exports.
