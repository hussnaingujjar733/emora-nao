# Architecture decisions

- Use FastAPI and Pydantic for a schema-driven API. SQLite is sufficient for the single-process development instance. Session locks preserve per-session order within that process.
- Generate dialogue via independent provider interfaces. The OpenAI adapter accepts a reply and provisional affect metadata and has no path to a robot command. The process keeps at most four prior dialogue exchanges for each of up to 256 sessions when model mode is enabled. SQLite keeps structured events without transcripts.
- Interpret affect with inspectable rules for the initial baseline. Treat conflicting cues and negations conservatively and keep user emotion and expressive behaviour independent.
- Use React Three Fiber for an original generic humanoid. The six registry IDs apply to the mock and browser backends. Physical approval is false for every entry.
- Use a same-origin Vite proxy in development. Defer public hosting and human-subject collection until approval.
- Use MediaRecorder and a bounded FFmpeg decoder with local PocketSphinx inference behind a replaceable transcriber interface. Review the transcript before sending it into dialogue.
- Use browser speech and render-frame events to measure playback. The client matches exact gesture IDs and runs fixed visual clips. Terminal browser measurements are stored with their interaction and remain independent of mock execution.
- Use a capability and safety metadata contract for robot adapters. Adapter implementations accept only allowlisted gesture IDs and must keep physical movement disabled until supervised hardware review. Webots retains its existing simulator queue; NAOqi is a read-only future physical adapter.
- Offer pinned Qwen3 CPU inference through a loopback-only llama.cpp connection. Reuse the structured reply schema, condition prompts and gesture policy. Record the reported model and token counts while keeping the default public deployments deterministic.
