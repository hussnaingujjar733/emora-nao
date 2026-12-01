# Development status

Branch: develop/emora-studio. Voice work extends the credential-free text studio at 6367533.

Microphone permission, start/stop/cancel, editable transcript, offline PocketSphinx, browser speech synthesis status and cancellation, and frame-based gesture timing are integrated. The browser uses six fixed visual clips and supports reduced motion. The research dashboard displays the latest recognition latency and playback trace. Raw audio and playback trace are not persisted.

Cloud verification uses synthetic speech, Chromium's simulated microphone and mocked speech synthesis callbacks. See TEST_RESULTS.md. Physical microphones and speakers, Safari and Firefox capture, recognizer performance on human speech, and physical NAO remain unverified. Paid API calls were disabled for verification.

Next milestone: real-device browser acceptance testing, transcription evaluation on licensed labelled audio, and durable session-scoped timing telemetry for research conditions. Analytics exports, deployment hardening, Webots and thesis materials remain open.
