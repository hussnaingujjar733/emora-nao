# Development roadmap

- Completed first slice: project structure, API health, credential-free dialogue, separate affect states, heuristic clarification and correction, gesture registry, mock adapter, browser studio, telemetry and cloud tests.
- Implemented and mock-tested: opt-in OpenAI adapter, bounded dialogue context, schema validation, timeout/fallback and usage estimates.
- Implemented: microphone permission and cancellation, offline transcription with synthetic fixtures, event-driven speech and approved visual gestures, and browser playback timing.
- Implemented: A/B/C session policies, strict OpenAI reply and affect schema, session timing persistence and CSV/JSON exports, plus reproducible recognition benchmarking.
- Next: run the device acceptance checklist and benchmark both recognizers on licensed labelled English speech after obtaining approved model access. Validate live OpenAI only after explicit authorization.
- Research: session/condition controls, scripted and generative baselines, repair ablation, scenario replay, agreement and latency measurements, CSV/JSON exports and statistical templates.
- Studio: dedicated Overview, Live Interaction, 3D Robot, Emotion Monitor, Behaviour Library, Experiment Studio, Analytics and Settings views.
- Deployment: verify hosting limits and costs, add HTTPS, authentication, rate limiting, persistence and secrets configuration.
- Physical NAO: verify the read-only identity probe with the lab robot and its SDK. Prepare supervised validation of separately reviewed physical behaviors.
- Thesis: prepare a verified literature review, hypotheses, ethics protocol, evaluation methodology, reproducibility steps and results templates.

The Webots NAO bridge now runs neutral, joy and concern clips for the exam scenario. Finish local desktop acceptance before freezing the simulated study protocol. Real model benchmarking and participant ethics approval remain separate tasks.

The B/C rehearsal profile fixes prompt text, scenario order and expected gesture, clarification and repair events. The automated runner has completed all 20 turns. The configured model-pilot route is covered by mock HTTP tests. Run a separately authorized capped live pilot and review the speech recognizer comparison before final participant protocol approval.

The in-browser reference comparison now runs all three conditions and exports their results without affecting the active conversation. Validate the full simulated NAO workflow from a user-facing HTTPS session, including spoken reply timing and gesture perception, before treating it as study evidence.

The optional Render Webots deployment profile includes a simulator readiness probe. Publish it on an authorized full-simulator instance and confirm the camera, gesture acknowledgements and setup checklist over its public HTTPS origin.

Use the optional pinned local model profile for a no-paid-API B/C pilot on a computer or Codespace with sufficient resources. Compare repeat runs under the same model, prompts and timing protocol before drawing conclusions about emotional appropriateness or response quality.

Start the live NAO Codespaces configuration and verify private HTTPS on port 7860. Run the hands-free acceptance steps on a user device and check audible playback, silence detection, gesture onset and interruption in that session.

The labelled emotion benchmark measures agreement and motion delivery using local Qwen3, Chromium and Webots. Use a separate development set to refine interpretation, then compare the frozen text baseline with a voice-prosody prototype on labelled spoken inputs. Build matched neutral and expressive replays before an approved observer study.

The Studio can reposition the real Webots observer camera from Chromium. If browser-side rendering is needed for the study, verify that the pinned R2025a renderer loads from the intended Codespaces origin before comparing client-side interaction and rendering latency to the existing Webots camera feed.
