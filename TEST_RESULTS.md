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
