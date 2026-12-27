# Simulated NAO study protocol

Draft for supervisor and ethics review. This protocol covers a simulated robot, researcher rehearsals and a proposed participant experiment. No participant results have been collected under this protocol.

## Research question

How does uncertainty-aware emotional adaptation and conversational repair affect perceived response appropriateness in a Webots NAO interaction?

The primary comparison is B versus C. It tests the combined adaptation policy. Isolating the effect of explicit repair would require a separately defined ablation.

| Condition | Dialogue and behaviour |
| --- | --- |
| B | Generative dialogue from the frozen model configuration and neutral robot behaviour. |
| C | The same model and configuration, with provisional affect, clarification, explicit repair and reviewed visual gestures. |

Both conditions use the same Webots NAO model, view, speech voice, timing instructions and session duration rules. Condition A remains available for rehearsals. Deterministic scenario rehearsals exercise the implementation and are kept out of the participant dataset. The versioned [software pilot profile](pilot_profile.json) fixes the prompts, outcomes and orders for repeatable pre-study checks.

## Session procedure

1. Obtain approval for the study procedure, recording policy and participant information sheet. Collect consent using the approved process before starting a participant session.
2. Assign a pseudonymous participant code and an order of B then C or C then B using balanced assignment. Allocate matched scenarios or counterbalance the scenario-to-condition mapping. Use the same instructions and an initial practice turn across orders.
3. Start each condition in a new API session with `mode: "study"`, the same pseudonymous `participant_id` and the assigned `condition_order` of `BC` or `CB`. Record the protocol version, scenario, condition, model snapshot, adapter settings and each playback or inference failure. Lock approved settings before data collection. Use the [study runbook](PILOT_RUNBOOK.md#local-qwen-study-smoke-test) to verify how the session is captured and exported.
4. Ask the primary rating after each condition using the same wording and scale. Proposed item for review: “How appropriate were the robot's responses for the situation?” Use a seven-point scale from “Not at all appropriate” to “Very appropriate.”
5. Record secondary ratings such as naturalness and perceived trust separately from automated events. Collect a short optional explanation if approved. Follow the approved retention and withdrawal procedure.

## Analysis plan

Pair B and C by participant and preserve the original order in the dataset. Report the paired rating differences, uncertainty intervals, sample size, missing pairs, exclusions and exact analysis procedure. Choose the sample size and analysis with the supervisor before recruitment. Software indicators include clarification request rate, correction acknowledgement, timeout rate and Webots gesture outcomes. These measures supplement, rather than replace, participant ratings.

Verify `llm_invoked` on accepted B/C study turns. Study inference errors stop the turn before it is saved. Record them with missing deliveries and define their handling before data collection. Report backend response time, model inference, observed time to first delivered playback and simulated clip duration separately. Combined playback queues Webots motion at the browser speech-start event and links the resulting timeline records. Verify audible speech and perceived timing during piloting before participant use.

## Readiness gates

- Validate the browser and the Webots workflow using the checklist in [the simulator guide](../simulation/README.md).
- Complete an explicitly authorized live model pilot and freeze the model snapshot, budget and fallback policy.
- Confirm the selected voice workflow, browser and simulator versions on the device used by participants.
- Obtain supervisor and ethics approval. Populate study results after data collection and analysis.
