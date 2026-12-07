# Development status

The release baseline from PR #1 passed both GitHub checks. The research milestone extends that baseline with fixed A/B/C session conditions, guarded OpenAI affect outputs, SQLite playback timing and CSV/JSON exports. The OpenAI path was exercised with mocks and paid requests disabled.

PocketSphinx remains the live recognizer. The benchmark reports WER and processing latency on three labelled synthetic clips. Faster-Whisper installed, but Cloud egress denied the model download. A local model directory can complete the comparison.

Physical microphone permissions, audible playback, perceived synchronization, Firefox and Safari capture, recognizer performance on human speech and physical NAO remain unverified. Follow BROWSER_ACCEPTANCE.md on a user device.

Next milestone: run the browser checklist and compare both recognizers on a licensed English corpus. A paid OpenAI smoke test requires explicit authorization and account access.

The Experiment Studio rehearsal supports versioned prompts, completed-run history, A/B/C review and comparison exports. Scenario turns are locked to their original condition and always use local demo dialogue. Browser device and participant study validation remain separate.
