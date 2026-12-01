# EMORA-NAO 2.0

A browser-based research platform in development for uncertainty-aware emotional adaptation and conversational repair. The current studio runs a text dialogue with an original generic 3D humanoid, a mock robot adapter, and per-session SQLite telemetry.

## Start the studio

From the repository root with Python 3.12 and Node.js 22 or later:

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
3. **Actually, I’m relieved!** Expect acknowledgement and a sadness-to-joy repair.

Try “Great, I failed my exam again” to see a clarification. “Read reply” requests browser speech synthesis when supported.

## Model configuration

The default provider returns deterministic demo replies. To use live OpenAI after explicit approval, configure `EMORA_ENABLE_PAID_API=1`, `EMORA_OPENAI_MODEL` (a model supporting Responses API JSON schemas), and securely inject `OPENAI_API_KEY` into the backend process. Optional `EMORA_INPUT_USD_PER_MILLION` and `EMORA_OUTPUT_USD_PER_MILLION` supply unit prices for estimates. The adapter sends one bounded request per eligible turn, with zero automatic retries. Clarification and explicit repair use local responses. On provider failure, the UI labels the deterministic fallback. Use this mode only on a trusted instance because public abuse controls and a hard monetary quota are pending.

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
