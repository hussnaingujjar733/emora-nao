# Development roadmap

- Completed first slice: project structure, API health, credential-free dialogue, separate affect states, heuristic clarification and correction, gesture registry, mock adapter, browser studio, telemetry and cloud tests.
- Implemented and mock-tested: opt-in OpenAI adapter, bounded dialogue context, schema validation, timeout/fallback and usage estimates.
- Implemented: microphone permission and cancellation, offline transcription with synthetic fixtures, event-driven speech and approved visual gestures, and browser playback timing.
- Implemented: A/B/C session policies, strict OpenAI reply and affect schema, session timing persistence and CSV/JSON exports, plus reproducible recognition benchmarking.
- Next: run the device acceptance checklist and benchmark both recognizers on licensed labelled English speech after obtaining approved model access. Validate live OpenAI only after explicit authorization.
- Research: session/condition controls, scripted and generative baselines, repair ablation, scenario replay, agreement and latency measurements, CSV/JSON exports and statistical templates.
- Studio: dedicated Overview, Live Interaction, 3D Robot, Emotion Monitor, Behaviour Library, Experiment Studio, Analytics and Settings views.
- Deployment: verify hosting limits and costs, add HTTPS, authentication, rate limiting, persistence and secrets configuration.
- Extensions: verify Webots model licenses and controller compatibility. Document a future disabled physical adapter and supervised approval requirements.
- Thesis: prepare a verified literature review, hypotheses, ethics protocol, evaluation methodology, reproducibility steps and results templates.

The Webots NAO bridge now runs neutral, joy and concern clips for the exam scenario. Finish local desktop acceptance before freezing the simulated study protocol. Real model benchmarking and participant ethics approval remain separate tasks.
