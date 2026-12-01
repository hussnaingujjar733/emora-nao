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
