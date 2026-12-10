# Reproduce the B/C pilot

Start the local Studio and official Webots NAO V5 using the [simulator guide](../simulation/README.md). Open the Studio once and confirm that the Webots controller is connected. Keep paid APIs disabled for automated rehearsals.

From the repository root:

```sh
npm --prefix frontend run pilot
```

Set `CHROMIUM_PATH` if you are using an installed Chromium binary. Otherwise install Playwright's browser with `npx playwright install chromium` from the frontend folder. To select a report directory, add `-- --output /path/to/new-pilot-run`.

The [pilot profile](pilot_profile.json) contains the frozen rehearsal prompts, B/C orders and expected policy events. The runner compares prompts with the server, dispatches instrumented browser speech events, plays real Webots gestures and checks both export records per turn. Both scenario orders must pass before the report is written. The JSON includes the profile hash, measured fields and browser version. Timing is descriptive software telemetry. Browser timestamps, server queue delay and simulated motion duration use distinct clocks.

## Recognizer comparison

Install the optional requirements and supply the official local Faster-Whisper model directory. Use a licensed labelled corpus for final method selection.

```sh
python -m pip install -r requirements-whisper.txt
python -m backend.speech_benchmark tests/fixtures/english.json \
  --whisper-model /path/to/faster-whisper-tiny.en --repetitions 3
```

JiWER counts normalized word errors. The runner resamples the same inputs once per engine comparison, then measures each transcription separately. Faster-Whisper loads on CPU with INT8 and two threads. Model load and audio decoding are outside the timed region. The bundled synthetic clips exercise the tooling. A missing model yields a baseline result plus an explicit comparison error. PocketSphinx remains the Studio recognizer.

## Live pilot controls

The standard launcher and automated runner use deterministic dialogue. After explicit live approval, use a dedicated local API instance with one server process. Configure `EMORA_ENABLE_PAID_API=1`, an approved `EMORA_OPENAI_MODEL`, a securely supplied `OPENAI_API_KEY`, and the approved positive `EMORA_MODEL_PILOT_REQUEST_LIMIT`. Requests to `POST /api/interactions` must select condition B or C, a versioned scenario and `"model_pilot": true` when starting the session. Ordinary sessions remain deterministic on this capped instance. Model choice and output limits are shared across conditions. Expected local C policy overrides are logged separately from actual model failures.

Every attempted model call counts against the ceiling, including failures. The ceiling applies to this process and resets on restart. It limits attempts rather than guaranteeing a currency amount. Configure account billing controls before authorizing a live run. Keep the software pilot output separate from participant measurements and complete device acceptance and supervisor and ethics approval before collection.
