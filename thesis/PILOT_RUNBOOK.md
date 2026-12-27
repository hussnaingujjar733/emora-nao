# Reproduce the B/C pilot

Start the local Studio and official Webots NAO V5 using the [simulator guide](../simulation/README.md). Open the Studio once and confirm that the Webots controller is connected. Keep paid APIs disabled and start the demo profile with `EMORA_ALLOW_DEMO=1` for the deterministic browser rehearsal.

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

## Local Qwen study smoke test

Start the [local Qwen profile](../README.md#study-mode-setup) on localhost or through your authorized private tunnel. Keep paid APIs disabled. Confirm that `GET /api/health` reports `local_model`. For the example below, use Bash with `curl` and `jq`.

Test the API with the versioned scenario `mixed-news-v1` and a synthetic participant code. Each condition gets a fresh session. The first request fixes the condition, mode, scenario, and optional participant fields. Follow-up requests reuse the returned session ID and send the next prompt exactly as registered. A warning about the unapproved scenario is expected during this software check. Supervisor and ethics approval apply independently of API mode.

```bash
bash <<'EOF'
set -eu
base=http://127.0.0.1:7860

run_study_arm() {
  local condition="$1" request first session second
  request=$(jq -nc --arg condition "$condition" '{
    mode: "study", condition: $condition, participant_id: "TEST01",
    condition_order: "BC", scenario_id: "mixed-news-v1",
    text: "Great, I failed my exam again."
  }')
  first=$(curl -fsS -H 'Content-Type: application/json' --data "$request" "$base/api/interactions") || return
  session=$(jq -er 'select(.mode == "study" and .metrics.llm_invoked) | .session_id' <<< "$first") || return
  request=$(jq -nc --arg session "$session" --arg text "Actually, I'm happy." '{
    session_id: $session, text: $text
  }')
  second=$(curl -fsS -H 'Content-Type: application/json' --data "$request" "$base/api/interactions") || return
  jq -er 'select(.mode == "study" and .metrics.llm_invoked) | .session_id' <<< "$second"
}

b=$(run_study_arm B)
c=$(run_study_arm C)
curl -fsS --get --data-urlencode "b=$b" --data-urlencode "c=$c" \
  --data-urlencode 'format=csv' "$base/api/research/comparison"
EOF
```

Expect two rows with `mode=study`, `participant_id=TEST01`, `condition_order=BC`, `scenario_version=v1` and `llm_invoked=True`. B should retain neutral gestures. C should clarify on the mixed-news prompt and record a repair on the correction. Use the same comparison query with `format=json` for the turn-level records, including C's `clarification_reason`. This API example only submits text, so both playback counts will be zero. The [browser acceptance checklist](../BROWSER_ACCEPTANCE.md#comparison-export-acceptance) covers linked playback. Study API errors return HTTP 503 for a missing provider or HTTP 502 for failed inference. Failed inference records a separate study failure. Use a new session after a recorded failure.

### Export field reference

| Comparison field | Meaning |
| --- | --- |
| `playback_runs` | Unique turns with a confirmed browser speech or visual completion or linked Webots completion. Mock execution, pending jobs and failed jobs provide no delivery evidence. Replays of the same delivered turn count once. |
| `mean_backend_response_ms` | Mean server handling time for the response, including configured inference and excluding playback. Older scripts can use the equivalent `mean_response_ms` alias. |
| `mean_llm_inference_ms` | Mean duration of provider calls from the backend. Empty when a comparison arm has no inference measurements. |
| `mean_end_to_end_ms` | Mean time from a turn's arrival to the server's receipt of its first confirmed playback completion. Includes operator wait and completion reporting. `end_to_end_samples` gives the number of timed turns. A completed turn in an older database may have no start timestamp. |
| `llm_provider`, `llm_model`, `llm_invoked` | Provider, model and invocation indicator. The comparison summarizes the arm. Inspect each turn's `metrics` for its exact model metadata and elapsed inference time. |
| `participant_id`, `condition_order`, `scenario_id`, `scenario_version` | Pseudonymous pairing code, assigned condition order, and versioned prompt set. Demo runs leave participant fields empty. |

Session exports retain individual playback attempts, motion duration in simulated milliseconds and per-turn `voice_transcribed`. A submitted transcript with transcription timing sets the latter to true. Use distinct runs for software rehearsal and approved data collection.

## Capped model pilot controls

The standard launcher starts local Qwen. The deterministic rehearsal runner requires explicit demo opt-in. After explicit live approval, use a dedicated local API instance with one server process. Configure `EMORA_ENABLE_PAID_API=1`, an approved `EMORA_OPENAI_MODEL`, a securely supplied `OPENAI_API_KEY`, and the approved positive `EMORA_MODEL_PILOT_REQUEST_LIMIT`. Requests to `POST /api/interactions` must select condition B or C, a versioned scenario and `"model_pilot": true` when starting the session. Sessions without an explicit mode use study mode and share the cap for B/C calls. Model choice and output limits are shared across conditions. Expected local C policy overrides are logged separately from actual model failures.

Model-pilot calls and explicit B/C study calls share the configured ceiling. Failed calls also count. The ceiling applies to this process and resets on restart. It limits attempts rather than guaranteeing a currency amount. Configure account billing controls before authorizing a live run. Keep the software pilot output separate from participant measurements and complete device acceptance and supervisor and ethics approval before collection.
