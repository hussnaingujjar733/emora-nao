# EMORA-NAO 2.0: A Privacy-Aware Multimodal Human-Robot Interaction Prototype with Webots Simulation

## Thesis manuscript draft

- **Author:** [Student name]
- **Institution:** ESILV Paris — [Department / track]
- **Programme:** [Degree programme]
- **Supervisor:** [Supervisor name]
- **Submission date:** [Date]
**Draft status:** Evidence-based technical thesis draft for ESILV Paris; institutional formatting, source verification and supervisor review are still required.

> This draft reports the software and simulation evidence currently present in the repository. It does not report a human-participant experiment, validated emotion recognition, or physical NAO movement. Those outcomes must not be inferred from the software benchmark.

## Abstract

This thesis presents EMORA-NAO 2.0, a multimodal human-robot interaction (HRI) research prototype that studies uncertainty-aware dialogue and conversational repair using a simulated NAO robot. The system accepts typed language, optionally transcribed speech, and an explicitly enabled laptop-camera expression cue. Its interaction policy separates provisional user-affect interpretation from robot expression, prioritizes textual self-report, asks for clarification when cues are uncertain, and restricts simulated gestures to an allowlist. Webcam inference is performed locally in the browser; the system transmits a derived cue and score rather than camera frames. Voice recordings are submitted to the configured transcription service, while raw audio and transcripts are not retained in the interaction event store. Webots R2025a supplies the simulated NAO V5 and controller-confirmed motion; a robot-adapter boundary reports capabilities while keeping physical NAO movement disabled.

Evaluation comprises software tests, a deterministic 20-turn B/C rehearsal, and a single 40-case synthetic Condition C benchmark using a local Qwen3 0.6B model, Chromium and Webots. All 40 benchmark motions completed, while the selected robot expression matched the authored target in 24 cases (60%; macro-F1 0.626). Clarification and repair policy outcomes matched 38/40 and 39/40 cases respectively. Median backend response time was 3,698.6 ms; instrumented browser speech-start-to-observed-motion-start was 223.5 ms and server queue-to-motion-start was 144.5 ms. These are single-run software measurements, not user-study results. No participant ratings were collected. The findings demonstrate an operational simulation and expose recognition errors, but do not establish improved appropriateness, trust, naturalness, or human emotion-recognition accuracy.

**Keywords:** human-robot interaction, conversational repair, uncertainty, multimodal interface, affective computing, Webots, NAO, privacy-aware design

## 1. Introduction

### 1.1 Background

Socially interactive robots must coordinate dialogue, expressive behaviour and a user's changing intentions. A robot that responds confidently to ambiguous or conflicting information can produce an inappropriate response; a robot that makes a cautious clarification can instead keep the interaction open to correction. HRI research therefore treats interaction as more than a mapping from an input label to a motion: the robot's timing, behaviour, context and the user's interpretation all matter [1, 2].

EMORA-NAO 2.0 is a research software prototype for exploring this problem with a simulated NAO V5. It supports typed messages, optional microphone transcription, and an opt-in local webcam expression cue. The core dialogue policy uses conditions A, B and C: a scripted neutral baseline, a neutral generative baseline, and an adaptive condition with provisional affect interpretation, clarification and repair. Webots provides repeatable robot motion and camera output. A browser-based studio presents the interaction and records structured telemetry.

Emotion-related inputs require particular caution. A text phrase, acoustic level, facial movement, or model-generated label is evidence with uncertainty, not direct access to a person's internal emotional state. The prototype therefore keeps the user's provisional affect separate from the robot's expressive action and gives clear textual self-report priority over a conflicting webcam cue. Facial blendshape rules are coarse heuristics and are not presented as a validated emotion recognizer [3, 4].

### 1.2 Problem statement

The engineering problem is to integrate dialogue, optional speech transcription, an opt-in camera cue, an uncertainty/repair policy, and robot simulation into a testable research workflow without allowing uncertain affect estimates to directly control unrestricted robot motion. A second problem is evidential: a successful system demonstration is not by itself evidence that a robot is more appropriate, natural, trustworthy, or emotionally accurate for human users.

### 1.3 Aim and objectives

The aim is to design and technically evaluate a privacy-aware multimodal HRI prototype for uncertainty-aware dialogue and conversational repair in Webots.

The objectives are to:

1. Specify a modular interaction architecture for text, voice transcription, optional local visual cues, dialogue policy, and robot simulation.
2. Implement A/B/C session conditions while keeping affect interpretation and robot-expression selection distinct.
3. Provide clarification and repair behaviours for uncertain or corrected turns.
4. Constrain simulated motion to reviewed gesture identifiers and report execution separately from selection.
5. Record reproducible interaction and timing evidence without storing raw camera frames or transcripts in the research event store.
6. Evaluate software-policy conformance and simulated motion on frozen software rehearsal profiles, and state the limits of those results.

### 1.4 Research questions

**RQ1.** How can optional text, transcribed voice, and local visual-expression cues be integrated into an uncertainty-aware dialogue system while preserving user control and limiting the transfer of raw media?

**RQ2.** To what extent does the implemented Condition C policy match the authored affect, clarification, repair, and robot-expression expectations in a frozen synthetic software benchmark?

**RQ3.** Can the selected allowlisted Webots motion be queued, completed, and linked to browser and server timing records in the simulated interaction workflow?

These questions concern system design and software/simulation behaviour. They do not ask whether human participants prefer Condition C or whether a model accurately recognizes real people's emotions.

### 1.5 Engineering hypotheses

The evaluation uses the following falsifiable engineering hypotheses rather than hypotheses about human perception:

- **H1 — Policy conformance:** On the frozen 40-case benchmark, the system will match the expected clarification and repair outcomes on at least 36 cases in each category.
- **H2 — Motion delivery:** Every benchmark case with a selected allowlisted gesture will receive a completed Webots controller event for that selected gesture.
- **H3 — Modality boundary:** In the tested implementation, camera frames will remain in browser-local processing, while only a bounded derived cue and score can be attached to an interaction; A/B conditions and named scenarios will remain unaffected by that cue.

H1's threshold is an engineering acceptance threshold chosen for this software evaluation; it is not a clinically or socially validated threshold. H3 is verified by implementation inspection and software tests, not by a network-security audit.

### 1.6 Scope and delimitations

The evaluated robot is the Webots R2025a NAO V5 simulation. The physical NAOqi adapter is an identity/probe and safety boundary; it does not execute physical movement. The webcam cue is opt-in and browser-local, but its accuracy, usability and fairness have not been validated on real participants. Voice is transcribed by an offline recognizer when available; normalized RMS voice energy is an acoustic level measure, not an emotion classifier. The frozen benchmark uses authored synthetic English text and one reported software run. Human-participant testing, real-world affect validation, a physical-robot experiment, and claims of improved user outcomes are outside the evidence in this draft.

## 2. Literature review

### 2.1 Socially interactive robots and HRI

Breazeal's work on sociable robots frames social interaction as an intentional design goal rather than a decorative feature [1]. Dautenhahn describes HRI as a multidimensional field involving the robot, human, task and interaction context [2]. Goodrich and Schultz survey HRI methods and emphasize that robot behaviour must be evaluated in relation to people and tasks, not only the robot's internal execution [5]. These perspectives motivate separating technical system performance from user-centred outcomes in EMORA-NAO.

In this project, the simulated robot has an approved gesture vocabulary, a camera view, and separate interaction and playback records. Those properties enable repeatable engineering tests. They do not establish that a gesture communicates the intended emotion to an observer; that requires independent human evaluation.

### 2.2 Affect inference and multimodal evidence

Affective computing has long explored computational treatment of emotion-related signals [6]. However, facial movements do not map one-to-one to emotional states across people and contexts. Barrett and colleagues review evidence challenging simple inferences from facial movement to discrete emotion [3]. D'Mello and Kory's review and meta-analysis of multimodal affect-detection systems likewise highlights the complexity of combining modalities and evaluating performance [4].

This literature supports a cautious architecture: the system labels camera output as a provisional expression cue; it does not claim to infer a person's true emotional state. A cue does not override a clear textual self-report and can prompt only a neutral clarification in the permitted standalone Condition C path. The current prototype combines webcam blendshape heuristics with text policy; RMS voice energy is recorded as telemetry and is not used as affect evidence. The system has not been evaluated for demographic performance, calibration, or validity against human labels.

### 2.3 Grounding, uncertainty and conversational repair

Conversation is jointly coordinated. Clark and Brennan's account of grounding describes how interlocutors establish and update mutual understanding [7]. Schegloff, Jefferson and Sacks analyse repair as an organized conversational practice through which speakers address problems in speaking, hearing or understanding [8]. Skantze's review connects turn-taking research to conversational systems and HRI [9].

EMORA operationalizes only a limited software subset of this broader theory. It detects selected lexical cues, negation, ambiguity and explicit corrections; it can ask for clarification and register a subsequent repair. This is a rule-and-model policy, not a complete computational theory of grounding. The system's event labels (clarification and repair) measure implemented behaviour, not whether a participant felt understood.

### 2.4 Human-centred and responsible system design

ISO 9241-210 describes human-centred design activities for interactive systems [10]. NIST's AI Risk Management Framework provides a voluntary structure for identifying and managing AI-related risks [11], and the ACM Code of Ethics provides professional principles relevant to privacy, transparency and avoiding harm [12]. These are useful design references, not evidence that EMORA is certified, compliant, or approved for human-subject research.

For this prototype, relevant safeguards include opt-in camera analysis, browser-local frame inference, bounded input schemas, a reviewed gesture registry, separation of user affect from robot expression, deterministic fallback, paid-model calls disabled by default, and documentation of unverified device behaviour. Before participant use, these software safeguards must be supplemented by institutional ethics review, informed consent, a data-management plan, access control and a tested deployment.

### 2.5 Research gap and contribution

The project does not claim a new general emotion-recognition method. Its contribution is a reproducible engineering prototype that connects uncertainty-aware dialogue and repair to a simulated robot, with optional media inputs and event-level playback telemetry. The study gap addressed here is practical integration and bounded technical evaluation. Whether this integration improves perceived interaction quality remains an open empirical question.

## 3. System design

### 3.1 Architecture

The system comprises five logical layers:

1. **Input:** typed text; browser microphone capture followed by server-side transcription; optional webcam stream.
2. **Interpretation and dialogue:** local affect rules, session condition, clarification/repair policy, and deterministic or structured dialogue provider.
3. **Gesture policy:** mapping from robot expression to an identifier in the reviewed gesture registry.
4. **Robot execution:** mock adapter for API tests and a Webots controller for simulated motion. The NAOqi physical adapter reports identity/capabilities but does not move the robot.
5. **Telemetry and evaluation:** SQLite event records, playback timings, versioned scenarios, benchmark runner, and CSV/JSON exports.

### 3.2 Conditions and interaction policy

Condition A supplies scripted neutral interaction. Condition B uses the selected dialogue configuration with neutral expressive behaviour. Condition C enables provisional affect adaptation, uncertainty-triggered clarification, and repair after an explicit correction. Conditions are fixed per session. The structured model provider cannot issue direct robot commands; local policy selects only allowlisted gestures.

The visual cue is restricted to four coarse categories (joy, sadness, anger, surprise) with a score threshold and separation margin. Repeated detections are used for temporal smoothing. When the score is strong and the text is neutral and unambiguous, a standalone Condition C interaction may ask a neutral clarification. A/B, named scenarios, clear textual affect and corrections take precedence.

### 3.3 Voice and camera data boundaries

The optional webcam uses MediaPipe face-landmarker blendshapes in the browser. Camera frames are not submitted to the API or stored by the interaction event store. A derived label and score may accompany a turn. The initial opt-in downloads a pinned runtime and model asset; real-device inference and the external asset-hosting behaviour require deployment verification.

Voice recordings are sent to the configured transcription endpoint for processing. The application holds audio in memory during the request and does not persist the raw recording or transcript in interaction event records. The response can include normalized RMS energy. A cloud-hosted deployment means the microphone recording leaves the user's device and reaches that server; the browser-local camera guarantee does not apply to voice. A public or participant deployment needs explicit notice, consent, HTTPS, access controls, retention rules and review of provider/configuration.

### 3.4 Robot adapter and safety boundary

The adapter metadata interface describes robot type, capabilities, connectivity and movement approval. Webots continues to use the existing simulator controller and queue. The NAOqi adapter keeps physical movement disabled. Gesture identifiers are allowlisted; arbitrary model-generated joint commands are not part of the interaction contract. A physical NAO test would require the exact model and SDK, a separately reviewed behaviour, supervisor authorization, a tested emergency-stop path, and target-hardware acceptance. No such test is reported here.

## 4. Methodology

### 4.1 Study type

This work is a design-and-evaluate software engineering study with a simulation-based technical evaluation. It is not a human-participant experiment. The evaluation combines automated tests, a deterministic workflow rehearsal, and a frozen synthetic benchmark. Results are descriptive and are not treated as inferential evidence about users.

### 4.2 Software and test environment

The benchmark report records Webots R2025a with the official NAO V5 model, local `qwen3-0.6b-q4_k_m`, and Chromium 156.0.8078.79. The captured benchmark timestamp is 13 December 2026. Paid API requests were disabled. Browser speech events were instrumented; they are not observations of audible speech or a participant's perceived synchrony. Backend unit and integration tests, a TypeScript/production build, and targeted browser tests were also used; exact test evidence and known failures are listed in `TEST_RESULTS.md`.

### 4.3 Frozen B/C rehearsal

The deterministic rehearsal profile `simulated-nao-bc-v1` defines two scenarios and both B/C and C/B condition orders, for 20 total turns. It verifies prompt order, expected clarification/repair policy, approved gesture selection, Webots execution, and linked export records. The dialogue provider is deterministic. Thus, the run is a system workflow check rather than a comparison of participant responses or a live generative-model performance test.

### 4.4 Frozen Condition C benchmark

The `nao-expression-benchmark-v1` profile contains 40 authored synthetic English cases, eight cases for each of five intended robot expressions: neutral, joy, concern, surprise and excitement. Cases include direct and indirect expressions, mixed cues, negation and two corrections with prior context. Each case starts a fresh Condition C session except for the context explicitly encoded in correction cases. The labels were authored before the run; they are software target labels, not independently annotated human affect.

The Chromium runner sends each case through the Studio, triggers instrumented speech and Webots playback, and reads the controller and linked export records. The report stores per-case outputs, errors, provider/model, timings, confusion matrices and the profile hash. The single captured run had 40 attempts and no trial errors or model fallbacks.

### 4.5 Measures

- **User-affect agreement:** match between the system's logged provisional user-affect label and the authored case label.
- **Robot-expression agreement:** match between the selected robot expression and the authored target expression.
- **Correct expression delivered:** expected expression selected and its corresponding Webots clip completed.
- **Clarification/repair conformance:** whether the policy outcome matched the authored expected flag.
- **Motion completion:** whether the Webots controller confirmed the queued clip as completed.
- **Timing:** backend response time; browser speech-start to browser-observed motion start; server queue-to-start; and Webots simulated clip duration. These clocks are reported separately.

Accuracy and macro-F1 are descriptive for this fixed benchmark. No p-values or confidence intervals are reported because this is one small, authored software test set, not a sample from a defined population.

### 4.6 Ethics and data handling

No participant recruitment, human ratings, or participant data collection is reported. Therefore, no ethics approval is claimed. Before any human study, the researcher must obtain institutional approval, finalize consent and withdrawal procedures, identify risks and inclusion criteria, set a retention/deletion policy, determine access controls, and freeze the study protocol. Any user-facing model or camera statement must avoid implying reliable emotion diagnosis.

## 5. Results

### 5.1 B/C deterministic rehearsal

The versioned rehearsal processed 20 turns: 10 in B and 10 in C. The B turns produced no clarifications or repairs; the C turns produced two clarifications and four repairs, matching the fixed profile's intended events. All 20 turns produced expected gestures and completed simulated motion, with linked speech and controller export records. Median backend response time was 0.52 ms in B and 0.61 ms in C; median Webots queue-to-start was 116.5 ms and 232.5 ms respectively. These response measurements describe a deterministic local rehearsal and should not be compared directly with the Qwen benchmark's multi-second response times.

### 5.2 Condition C synthetic benchmark

All 40 attempts completed a Webots clip, with zero recorded trial errors and zero model fallbacks. The selected expression and completed expression matched the authored target in 24/40 cases (60%). Robot-expression macro-F1 was 0.626. User-affect agreement was 24/40 (60%) and user-affect macro-F1 was 0.645. The policy matched expected clarification on 38/40 cases and expected repair on 39/40 cases.

| Intended robot expression | Correctly delivered | Motion completed |
| --- | ---: | ---: |
| Neutral | 8/8 | 8/8 |
| Joy | 5/8 | 8/8 |
| Concern | 5/8 | 8/8 |
| Surprise | 3/8 | 8/8 |
| Excitement | 3/8 | 8/8 |

All 16 expression misses selected neutral. The benchmark report notes that all five indirect-surprise cases and all five indirect-excitement cases were classified as neutral in this run. This is an observed weakness on the frozen cases, not a general estimate of performance on natural conversation.

| Timing measure | n | Median (ms) | 95th percentile (ms) |
| --- | ---: | ---: | ---: |
| Backend response | 40 | 3,698.6 | 4,940.7 |
| Instrumented browser speech-start to observed motion-start | 40 | 223.5 | 437.0 |
| Server Webots queue-to-start | 40 | 144.5 | 275.0 |
| Webots clip duration (simulator time) | 40 | 672.0 | 1,600.0 |

### 5.3 Software and browser verification

Repository evidence records 131 backend tests passing after the later deployment-tuning change. The production frontend build passed, with an existing large 3D-bundle warning. Four targeted browser checks passed for device selection/cleanup, face-cue fallback and blendshape discrimination. In the complete 34-test browser run recorded for the multimodal milestone, 28 passed and six failed before microphone recording began because the test environment did not provide the required file-backed virtual microphone. External model/runtime hosts were unavailable in that environment, so live face-model inference was not verified there. These caveats must accompany any summary of test status.

## 6. Discussion

### 6.1 RQ1: multimodal integration and privacy

The prototype demonstrates a concrete integration path for text, transcribed voice and an optional local visual cue. It uses explicit opt-in for visual analysis, disposes of camera streams when controls close, and keeps raw frames in the browser. The server stores derived cue/score fields rather than images. Voice has a different boundary: recordings are transmitted to the transcription server, so cloud hosting moves audio off-device even though the application does not persist it. The implementation therefore supports a limited data-minimization claim, not a blanket claim that all modalities remain local.

The face classifier computes simple averages over selected blendshapes and uses fixed thresholds. Its scores are heuristic outputs and are not calibrated probabilities. The feature's tests establish that the code maps selected synthetic blendshape values to labels as designed; they do not establish psychological validity, robustness to lighting or camera position, demographic fairness, or user acceptance.

### 6.2 RQ2: affect, clarification and repair conformance

H1 was met on the specified synthetic benchmark thresholds: clarification matched 38/40, and repair matched 39/40. The 24/40 expression agreement, macro-F1 of 0.626, and systematic neutral errors for indirect surprise/excitement reveal that meeting policy-flag thresholds does not mean affect interpretation is reliable. The benchmark is useful for regression detection because prompts and expected outputs are frozen; it is not representative of spontaneous human speech and the expected labels are authored rather than independently validated.

The 20-turn rehearsal shows that B and C software paths can preserve condition ordering and exercise repair logic. Because its dialogue is deterministic and prompts are fixed, it provides no evidence that adaptive interaction improves perceived appropriateness or trust.

### 6.3 RQ3: simulated motion and timing

H2 was met for the captured benchmark: all 40 selected clips completed, while only 24 were the expected expression. This separates delivery reliability from interpretation quality. The timing measures demonstrate how browser observation, server queueing and simulator time can be logged, but browser speech was instrumented and Webots duration uses simulator time. They do not measure acoustic onset, human-perceived synchrony, or physical-robot latency.

### 6.4 Overall contribution

The main contribution is an integrated and testable simulation workflow with explicit uncertainty and modality boundaries. It supports future controlled studies by freezing scenarios, logging condition and controller events, and separating mock, simulated and physical execution. Its most important negative result is that flawless motion execution can coexist with substantial expression-selection errors. Future evaluation should therefore keep interpretation quality, motion delivery and subjective human response as separate outcomes.

## 7. Limitations

1. **Synthetic prompts:** the 40 benchmark items are authored English examples, not a naturalistic or independently labelled corpus.
2. **Single software run:** no repeated seeds, model variation, independent coder agreement, statistical uncertainty or external replication are reported.
3. **Limited classes and policy:** the prototype supports a small fixed emotion/expression mapping and conservative local rules; this is not broad emotion understanding.
4. **No participants:** there are no ratings of appropriateness, naturalness, trust, engagement, intelligibility or perceived synchrony.
5. **No validated multimodal recognition:** webcam blendshapes are heuristic; RMS energy is not prosody-based emotion recognition; no cross-modal human-label study has been conducted.
6. **Deployment dependence:** model loading depends on network-accessible pinned assets unless packaged locally. Device permissions, secure-origin behaviour, cloud audio processing and accessibility require target-environment checks.
7. **Timing validity:** instrumented browser speech events and simulator clocks are not equivalent to real audible speech or human perception.
8. **Hardware boundary:** physical NAO movement and other vendor adapters have not been validated. The current NAOqi path is read-only and physical motion remains disabled.
9. **Security and data governance:** the development system is not automatically suitable for public deployment or participant data. Authentication, authorization, retention, backup and threat-model checks are deployment gates.
10. **Scope of software tests:** automated tests demonstrate specified software behaviour in a controlled environment; they do not establish real-world safety or effectiveness.

## 8. Conclusion and future work

EMORA-NAO 2.0 demonstrates a privacy-conscious, uncertainty-aware multimodal HRI software prototype connected to a Webots NAO V5 simulation. It integrates text policy, offline voice transcription, an opt-in browser-local expression cue, clarification and repair, allowlisted gestures, controller-confirmed simulation, and structured telemetry. The frozen software benchmark achieved complete motion delivery but only 60% correct expression delivery on its authored 40-case set. This supports a bounded engineering conclusion: the simulation and logging workflow is operational, while interpretation errors remain visible and human-facing benefit is untested.

The next steps are to (1) repeat the benchmark across controlled model/runtime configurations and extend an independently reviewed development set; (2) complete laptop/device acceptance and verify the deployed data path; (3) finalize a human-participant protocol, validated measures, sample-size rationale and analysis plan with the supervisor; (4) obtain institutional ethics approval before recruiting; and (5) treat physical NAO integration as separate future work requiring lab supervision, robot-specific reviewed behaviours and a verified emergency stop. Until those steps are complete, no claim of improved human outcomes or physical-robot readiness is justified.

## References

Reference entries below use standard bibliographic metadata and DOI/publisher links where available. Verify each record and apply the institution's required citation style before submission.

1. Breazeal, C. (2003). Toward sociable robots. *Robotics and Autonomous Systems, 42*(3–4), 167–175. https://doi.org/10.1016/S0921-8890(02)00373-1
2. Dautenhahn, K. (2007). Socially intelligent robots: Dimensions of human–robot interaction. *Philosophical Transactions of the Royal Society B: Biological Sciences, 362*(1480), 679–704. https://doi.org/10.1098/rstb.2006.2004
3. Barrett, L. F., Adolphs, R., Marsella, S., Martinez, A. M., & Pollak, S. D. (2019). Emotional expressions reconsidered: Challenges to inferring emotion from human facial movements. *Psychological Science in the Public Interest, 20*(1), 1–68. https://doi.org/10.1177/1529100619832930
4. D’Mello, S. K., & Kory, J. (2015). A review and meta-analysis of multimodal affect detection systems. *ACM Computing Surveys, 47*(3), Article 43. https://doi.org/10.1145/2682899.2682956
5. Goodrich, M. A., & Schultz, A. C. (2007). Human–robot interaction: A survey. *Foundations and Trends in Human–Computer Interaction, 1*(3), 203–275. https://doi.org/10.1561/1100000005
6. Picard, R. W. (1997). *Affective computing*. MIT Press.
7. Clark, H. H., & Brennan, S. E. (1991). Grounding in communication. In L. B. Resnick, J. M. Levine, & S. D. Teasley (Eds.), *Perspectives on socially shared cognition* (pp. 127–149). American Psychological Association. https://doi.org/10.1037/10096-006
8. Schegloff, E. A., Jefferson, G., & Sacks, H. (1977). The preference for self-correction in the organization of repair in conversation. *Language, 53*(2), 361–382. https://doi.org/10.2307/413107
9. Skantze, G. (2021). Turn-taking in conversational systems and human-robot interaction: A review. *Computer Speech & Language, 67*, Article 101178. https://doi.org/10.1016/j.csl.2020.101178
10. International Organization for Standardization. (2019). *Ergonomics of human-system interaction—Part 210: Human-centred design for interactive systems* (ISO Standard No. 9241-210:2019). https://www.iso.org/standard/77520.html
11. National Institute of Standards and Technology. (2023). *Artificial Intelligence Risk Management Framework (AI RMF 1.0)* (NIST AI 100-1). https://doi.org/10.6028/NIST.AI.100-1
12. Association for Computing Machinery. (2018). *ACM Code of Ethics and Professional Conduct*. https://doi.org/10.1145/3274591

## Appendices

### Appendix A. Reproducibility artifacts

- Condition C benchmark profile: `thesis/emotion_benchmark_v1.json`
- B/C deterministic rehearsal profile: `thesis/pilot_profile.json`
- Benchmark per-case CSV: `thesis/results/nao-expression-benchmark-v1.csv`
- Benchmark detailed JSON: `thesis/results/nao-expression-benchmark-v1.json`
- Benchmark procedure and metric definitions: `thesis/EMOTION_BENCHMARK.md`
- B/C pilot report and runbook: `thesis/PILOT_RESULTS.md`, `thesis/PILOT_RUNBOOK.md`
- Study workflow draft: `thesis/PROTOCOL.md`, `thesis/GESTURE_REPAIR_STUDY.md`

The benchmark profile SHA-256 recorded in the run report is `0db42653898587f13661646439cfaefa3be74c2cc3962ae52a8926fc84a029d4`. The report records timestamp, model, browser version, condition, trial count, outcomes and timing observations. Preserve these artifacts with any thesis revision that quotes the results.

### Appendix B. Pre-participant readiness checklist

- [ ] Supervisor approves the final research question, conditions and frozen protocol.
- [ ] Institutional ethics review is approved before recruitment or participant data collection.
- [ ] Consent, withdrawal, accessibility, debriefing and incident procedures are approved.
- [ ] Sample size and paired-analysis plan are justified and written before data collection.
- [ ] Validated rating instruments and scoring rules are selected and cited.
- [ ] Inclusion/exclusion, missing-data and technical-failure handling are prespecified.
- [ ] Audio/video processing, network destination, derived data, retention and deletion are disclosed.
- [ ] HTTPS, authentication, researcher access control, backup and deployment threat model are tested.
- [ ] Device acceptance is completed on the actual participant hardware and browser.
- [ ] Any physical NAO study has separate lab approval, robot-specific validation and emergency-stop testing.

### Appendix C. Author and institution fields to complete

Insert the institution's required title-page format, declaration, acknowledgements, table of contents, list of figures/tables, glossary, citation style, word count, and supervisor-approved study documents. These administrative and locally required sections cannot be inferred from the repository.
