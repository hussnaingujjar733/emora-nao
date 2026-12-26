# EMORA-NAO 2.0 — LLM-Assisted Emotional Expression on a Simulated NAO

## Abstract

A social robot must select an expression that fits a conversation and execute it in a way that can be observed and evaluated. This thesis presents EMORA-NAO 2.0, a browser-based system that combines a local language model with an uncertainty-aware policy and a reviewed gesture library for a Webots NAO V5. The model contributes dialogue and provisional affect interpretation. A local policy resolves competing cues and maps the resulting robot expression to an approved gesture. The Studio records model decisions and simulator acknowledgements separately. Optional speech transcription and browser-local visual cues provide additional inputs with different data-handling boundaries.

The technical evaluation used a 20-turn deterministic rehearsal and a frozen 40-case benchmark with local Qwen3 0.6B. The reference benchmark delivered the intended expression in 24 of 40 cases. A later paired rerun of the same benchmark compared baseline and revised affect policies while holding the model and gesture library fixed. Correct expression delivery increased from 24 to 30 cases. Clarification agreement decreased from 38 to 37 cases and repair agreement stayed at 39. Webots completed every queued benchmark motion in both paired runs. These results establish end-to-end software operation and identify a remaining gap between motion completion and expression selection. A separate browser acceptance rehearsal captured 32 gesture labels across two completed runs and identified recurring confusions for further calibration. The benchmark data are authored test cases. The rehearsal provides descriptive workflow evidence for the simulated system.

**Keywords** LLM-assisted robotics, emotional expression, human–robot interaction, conversational repair, Webots, NAO

## 1. Introduction

### 1.1 Background

Socially interactive robots must coordinate dialogue, expressive behaviour and a user's changing intentions. A robot that responds confidently to ambiguous or conflicting information can produce an inappropriate response; a robot that makes a cautious clarification can instead keep the interaction open to correction. HRI research therefore treats interaction as more than a mapping from an input label to a motion: the robot's timing, behaviour, context and the user's interpretation all matter [1, 2].

EMORA-NAO 2.0 is a research software prototype for exploring this problem with a simulated NAO V5. It supports typed messages, optional microphone transcription, and an opt-in local webcam expression cue. The core dialogue policy uses conditions A, B and C: a scripted neutral baseline, a neutral generative baseline, and an adaptive condition with provisional affect interpretation, clarification and repair. Webots provides repeatable robot motion and camera output. A browser-based studio presents the interaction and records structured telemetry.

Emotion-related inputs require particular caution. A text phrase, acoustic level, facial movement, or model-generated label is evidence with uncertainty, not direct access to a person's internal emotional state. The prototype therefore keeps the user's provisional affect separate from the robot's expressive action and gives clear textual self-report priority over a conflicting webcam cue. Facial blendshape rules are coarse heuristics and are not presented as a validated emotion recognizer [3, 4].

### 1.2 Problem statement

An LLM can interpret indirect expressions in dialogue, yet its judgement may conflict with an explicit self-report or with the interaction context. A robot also has a limited expressive vocabulary. An input label such as fear or frustration may therefore map to a supportive robot expression such as concern. This system needs a repeatable way to select an expression, handle ambiguity, and verify that the selected movement completed. A successful controller event demonstrates motion delivery. Agreement with the intended expression must be measured independently.

Regular access to physical NAO hardware was unavailable during the internship in Aix-en-Provence. Webots supplied a repeatable NAO V5 environment with a controlled gesture library and camera. Simulation enabled repeated tests of policy and motion with an unchanged embodiment. Transfer to physical hardware remains a separate validation task.

### 1.3 Aim and research questions

The aim is to design and technically evaluate an LLM-assisted system that expresses emotions through reviewed simulated NAO gestures. The implementation separates provisional user affect from robot expression and maintains a controller-level record of what was executed.

**Primary question.** How accurately does the combined local model and affect policy select and deliver predefined expressions on a frozen benchmark for a simulated NAO?

**RQ1.** How can structured language-model output, text, transcribed speech, and optional visual cues be integrated into a bounded expression-selection workflow?

**RQ2.** How does the revised affect policy change expression delivery, clarification, and correction agreement when the model, test cases, and gesture vocabulary are held fixed?

**RQ3.** How consistently can the simulator complete selected gestures and link their timing to the original dialogue turn?

The engineering evaluation uses predefined target labels and controller events. Human recognition of a gesture, perceived appropriateness, and the standalone contribution of the model require separate controlled comparisons.

## 2. Literature review

### 2.1 Scope and approach

This focused narrative review examines how a social robot can infer a provisional affect label, select an executable expression, and support recovery when an observer interprets that expression differently. Sources were selected for their relevance to human–robot interaction (HRI), affect inference, conversational repair, embodied language models, or the perception of expressive movement. It combines foundational reviews with directly relevant experiments, recent benchmarks, and design guidance. The synthesis distinguishes the outcomes measured in each source from the outcomes EMORA can measure. It is a targeted review with no systematic screening or pooled effect estimate.

### 2.2 Socially interactive robots and levels of evaluation

Breazeal treats social behaviour as part of the design of the robot's interaction loop [1]. Dautenhahn describes social intelligence in relation to the robot's embodiment, the human partner, and the task [2]. Goodrich and Schultz situate HRI evaluation in the relationship between those components [5]. Together, these accounts motivate three linked levels of evaluation for this thesis. **Selection** asks whether the system chose the intended robot expression for a conversation. **Execution** asks whether the simulator completed the corresponding motion. **Perception** asks what a viewer understood from the movement. Each level requires a different source of evidence: authored cases, controller events, or observer responses.

A robot may acknowledge a user's reported sadness with a concerned posture. The inferred user affect and the robot's expression then have different labels, and either can be evaluated independently. A later viewer may interpret the posture as Surprise. The engineering benchmark covers selection and execution. The separate observer workflow evaluates how expressive movement is understood.

### 2.3 Affect inference and multimodal uncertainty

Picard's work established affective computing as a field concerned with recognising, representing and responding to emotion-related signals [6]. Barrett et al. review how facial movements vary across people and situations and how the same movement can support different interpretations [3]. D'Mello and Kory review multimodal detection and meta-analyse reported performance across different affect categories, input combinations and evaluation settings [4]. Multimodal evidence offers more ways to resolve ambiguity, but its usefulness depends on cue quality, context and the evaluation dataset. Adding a signal also creates a decision about when to defer to it or ask for clarification.

The distinction matters in EMORA. Text and transcribed speech enter the language policy. Transcription can change or omit affect-relevant words, so voice input cannot be treated as an independent validation of a text-based inference. Browser-local facial blendshapes provide a coarse cue that may prompt a neutral clarification in standalone Condition C. A clear textual self-report has priority. Voice RMS describes signal amplitude. Each of these signals has a different evidential role. Guo et al. show why agreement between confidence scores and observed correctness requires explicit checking in a defined evaluation setting [18]. Their experiments concern classifier calibration. The corresponding implication here is to treat model scores and facial cues as uncalibrated until their empirical reliability is measured on suitable human-labelled data.

### 2.4 Language models, emotion benchmarks and robot action

EmoBench distinguishes understanding an emotion and its cause from applying that understanding to a response decision, using authored scenarios in English and Chinese [16]. EmoBench-M extends the evaluation to dynamic audiovisual and textual material [20]. These benchmarks illustrate how understanding an affective situation and deciding what to do can be evaluated separately. Their tasks differ from the physical legibility of a specific NAO movement. EMORA's frozen English scenarios evaluate a further distinction: which expression the combined local Qwen3 and affect policy select and whether the simulator delivers it. The benchmark labels capture an intended response for a defined scenario; they leave open how natural or appropriate a viewer would find that response. The Qwen3 technical report identifies the underlying model family [21]. Performance of the quantized local build is established separately by this thesis's benchmark.

Embodied language-model systems illustrate two different ways to connect language to action. SayCan grounds language-selected skills in the robot's available capabilities and the current task [17]. PaLM-E incorporates trained visual and state encodings directly into a multimodal language model [19]. Both studies evaluate embodied reasoning or task performance. EMORA uses an inspectable boundary suitable for its smaller research question. The language model supplies structured dialogue and provisional affect output; a separate policy checks that output and maps a selected expression to a reviewed gesture. This separation lets the paired benchmark keep the model and gesture library fixed while revising the affect policy. Estimating the LLM's independent contribution would require running the same tasks against a rules-only baseline.

### 2.5 Grounding, turn-taking and two forms of repair

Clark and Brennan describe grounding as coordination through which interlocutors establish sufficient mutual understanding for the task [7]. Schegloff et al. describe the organisation of repair when speaking, hearing or understanding becomes problematic [8]. Skantze relates turn-taking research to conversational systems and HRI, where audibility, timing and interruption affect whether a conversation can proceed [9]. These accounts motivate a design in which ambiguity can trigger a clarification and a later correction can revise the working interpretation. EMORA's logged clarification and repair events measure whether those programmed steps occurred. Feeling understood would require its own participant measure.

The proposed gesture study applies a related idea to a different signal. After viewing an initial silent movement, the observer reports the emotion they perceived. The adaptive strategy can use that report to select a second clip intended to express the same emotion. The fixed strategy uses a predefined alternate for the initial stimulus. The first is a test of observer-informed gesture selection; the conversation policy instead updates the robot's interpretation of a user's affect. The distinction determines the metric: agreement with an authored repair flag for the conversation and incorrect-to-correct recovery with named misreadings for a future observer study.

### 2.6 Expressive posture, camera viewpoint and simulation

Coulson examined how static body postures were attributed to emotions, including confusions and viewpoint dependence [13]. Rigat's review of earlier NAO work describes how human posture cues were adapted to the robot's joint geometry and how small posture differences could affect perception [15]. Beck et al. examined children's interpretation of emotional body language shown by a humanoid robot [14]. These studies motivate treating joint geometry, movement design, view and observer population as explicit parts of stimulus design. They also suggest inspecting confusion patterns at clip level, since an aggregate recognition rate can hide the same unintended label appearing repeatedly.

Rigat's master's thesis provides a close methodological precedent. It compared 12 gestures across physical NAO and an aligned Unity representation in a within-participant design with 24 observers. Recognition was 77.8% with physical NAO and 75.7% in Unity, with (t(23)=0.44) and (p=.66) [15]. That result is a non-significant difference for the selected gestures and sample. Demonstrating equivalence would require an explicit equivalence margin and suitable precision. Transfer to Webots, browser video or new gesture variants likewise requires new measurements. In EMORA, the camera view is a controlled factor, with framing held constant across both clips within a trial. Silent clips isolate visual interpretation. Speech timing and audiovisual appropriateness are reserved for a separate experiment.

### 2.7 Human-centred and responsible design

ISO 9241-210 describes human-centred design activities for interactive systems [10]. The NIST AI Risk Management Framework and ACM Code of Ethics provide complementary guidance on risk assessment, transparency and data handling [11, 12]. This motivates opt-in camera analysis, local processing of frames, bounded model outputs, a reviewed gesture registry and explicit documentation of unverified behaviour. Before running a participant study, the remaining requirements include institutional approval, informed consent, a data-management plan and a private deployment with tested access controls. Privacy and accessibility also affect interpretation of results. An unreadable video or inaccessible response control is an acquisition failure and should be recorded separately from an incorrect emotion label.

### 2.8 Synthesis and research gap

The relevant open question for this project is whether selecting a repeat movement using the observer's particular misreading gives better recovery than a preselected alternate for the same initial movement. The cited literature gives reasons to expect effects of context, posture and view. It leaves the outcome of that comparison for EMORA's stimuli and protocol open. A credible test needs an independent calibration set, comparable exposure to both strategies, balanced allocation, a predefined treatment of unclear answers and playback failures, and reporting at the observer level. The thesis establishes the technical path from interpretation through gesture execution and reports browser rehearsal evidence. The comparative observer outcome remains a separate empirical question.

| Literature area | What prior work can establish | Consequence for EMORA |
| --- | --- | --- |
| Multimodal affect and emotion benchmarks [3, 4, 16, 20] | Agreement under defined inputs and target labels | Keep affect provisional and score expression selection separately |
| Embodied language models [17, 19] | Language-conditioned skill selection or embodied task performance | Use reviewed gestures and check delivery with controller records |
| Grounding and turn-taking [7, 8, 9] | How interaction handles uncertainty and problems in understanding | Log dialogue clarification and distinguish it from observer-informed gesture repair |
| Posture, viewpoint and NAO [13, 14, 15] | Recognition and confusions for specified stimuli and observers | Compare two views, freeze clips and calibrate alternate gestures independently |

## 3. System design

### 3.1 Architecture

The system comprises five logical layers. Figure 3.1 shows the execution path and the two media data boundaries.

1. **Input:** typed text; browser microphone capture followed by server-side transcription; optional webcam stream.
2. **Interpretation and dialogue:** local affect rules, session condition, clarification/repair policy, and deterministic or structured dialogue provider.
3. **Gesture policy:** mapping from robot expression to an identifier in the reviewed gesture registry.
4. **Robot execution:** mock adapter for API tests and a Webots controller for simulated motion. The NAOqi physical adapter reports identity/capabilities but does not move the robot.
5. **Telemetry and evaluation:** SQLite event records, playback timings, versioned scenarios, benchmark runner, and CSV/JSON exports.

![EMORA data flow. The browser derives optional visual cues locally. The server combines dialogue and provisional affect, selects an approved expression, and records the simulated controller outcome.](overleaf/figures/architecture.png)

### 3.2 Conditions and interaction policy

Condition A supplies scripted neutral interaction. Condition B uses the selected dialogue configuration with neutral expressive behaviour. Condition C enables provisional affect adaptation, uncertainty-triggered clarification, and repair after an explicit correction. Conditions are fixed per session. The structured model provider cannot issue direct robot commands; local policy selects only allowlisted gestures.

| Condition | Dialogue provider | Expression policy |
| --- | --- | --- |
| A | Scripted | Neutral |
| B | Configured provider | Neutral |
| C | Configured provider | Provisional affect, clarification, repair, and reviewed expression |

When enabled, Qwen3 0.6B runs through a loopback llama.cpp endpoint. The structured response supplies dialogue and provisional affect information. A direct self-report, explicit correction, contradictory cues, or uncertainty can lead the local policy to override the response or choose clarification. The resulting interpretation is mapped to a robot expression and a registered gesture identifier. Model errors can fall back to deterministic dialogue. Provider and fallback fields remain available in the event evidence.

For example, a clearly stated worry can produce the robot expression Concern. Relief may map to the Joy motion in the reviewed vocabulary. The logged human-affect and robot-expression labels remain distinct. The browser can coordinate a motion with speech playback, and the Webots controller supplies a separate completion event.

The visual cue is restricted to four coarse categories (joy, sadness, anger, surprise) with a score threshold and separation margin. Repeated detections are used for temporal smoothing. When the score is strong and the text is neutral and unambiguous, a standalone Condition C interaction may ask a neutral clarification. A/B, named scenarios, clear textual affect and corrections take precedence.

### 3.3 Voice and camera data boundaries

The optional webcam uses MediaPipe face-landmarker blendshapes in the browser. Camera frames are not submitted to the API or stored by the interaction event store. A derived label and score may accompany a turn. The initial opt-in downloads a pinned runtime and model asset; real-device inference and the external asset-hosting behaviour require deployment verification.

Voice recordings are sent to the configured transcription endpoint for processing. The application holds audio in memory during the request and does not persist the raw recording or transcript in interaction event records. The response can include normalized RMS energy. A cloud-hosted deployment means the microphone recording leaves the user's device and reaches that server; the browser-local camera guarantee does not apply to voice. A public or participant deployment needs explicit notice, consent, HTTPS, access controls, retention rules and review of provider/configuration.

### 3.4 Robot adapter and safety boundary

The adapter metadata interface describes robot type, capabilities, connectivity and movement approval. Webots continues to use the existing simulator controller and queue. The NAOqi adapter keeps physical movement disabled. Gesture identifiers are allowlisted; arbitrary model-generated joint commands are not part of the interaction contract. A physical NAO test would require the exact model and SDK, a separately reviewed behaviour, supervisor authorization, a tested emergency-stop path, and target-hardware acceptance. No such test is reported here.

## 4. Methodology

### 4.1 Study type

The thesis uses a design-and-evaluate engineering method. Its completed evidence comprises automated checks, a deterministic workflow rehearsal, a frozen synthetic benchmark, a paired software comparison, and a browser acceptance rehearsal. The software comparisons use scripted turns or scenarios as observations. The browser rehearsal records two emotion labels per completed trial. The findings are descriptive and scoped to the tested profiles and deployments.

### 4.2 Software and test environment

The benchmark used Webots R2025a with the official NAO V5 and Chromium 156.0.8078.79. The model was the local `qwen3-0.6b-q4_k_m` configuration. Paid model requests were disabled. Browser speech events were instrumented. The local execution environment provides functional timing evidence for the software event path. Audio heard by users, speaker-to-motion synchrony, and physical robot latency require target-device measurements.

### 4.3 Frozen B/C rehearsal

The deterministic rehearsal profile `simulated-nao-bc-v1` defines two scenarios and both B/C and C/B condition orders, for 20 total turns. It verifies prompt order, expected clarification/repair policy, approved gesture selection, Webots execution, and linked export records. The dialogue provider is deterministic. Thus, the run is a system workflow check rather than a comparison of participant responses or a live generative-model performance test.

### 4.4 Frozen Condition C benchmark

The `nao-expression-benchmark-v1` profile contains 40 authored English cases, eight for each intended robot expression: neutral, joy, concern, surprise, and excitement. Cases include direct and indirect statements, mixed cues, negation, and corrections with prior context. Each case uses a fresh Condition C session except for the context supplied in correction cases. The runner submits each case in Chromium, invokes speech and Webots playback, and verifies the controller and linked export records. The target labels were authored for software checking.

The reference run was captured on 13 December 2026 using interaction revision `c9b75b6`. On 21 December, a separate pair of runs compared baseline `ab24e0d` and the revised interaction policy reviewed in pull request 15. Both paired runs used the same profile hash, model identifier, browser version, and Webots motion profile. A separate set of 13 synthetic utterances guided development. The revised policy added support for first-person indirect surprise and anticipation and constrained third-person interpretations. The comparison attributes changes to the complete policy revision, which included local rule and prompt changes.

The archived JSON reports include case IDs, intended and selected expressions, motion outcomes, clarification, repair, model identity, and per-case timing. Appendix A lists the original and paired run artifacts.

### 4.5 Measures

- **User-affect agreement:** match between the system's logged provisional user-affect label and the authored case label.
- **Robot-expression agreement:** match between the selected robot expression and the authored target expression.
- **Correct expression delivered:** expected expression selected and its corresponding Webots clip completed.
- **Clarification/repair conformance:** whether the policy outcome matched the authored expected flag.
- **Motion completion:** whether the Webots controller confirmed the queued clip as completed.
- **Timing:** backend response time; browser speech-start to browser-observed motion start; server queue-to-start; and Webots simulated clip duration. These clocks are reported separately.

Scores are reported as counts, proportions, and macro-F1 on the authored profile. The paired comparison matches cases by identifier and counts changes in correct delivery. Results describe the fixed stimulus set. Its deliberate class balance and authored labels limit inference to natural conversations.

### 4.6 Ethics and data handling

No recruited-participant data enter the analysis. The browser rehearsal used the development workflow for acceptance testing. No ethics approval is claimed for a participant study. Before any human study, the researcher must obtain institutional approval, finalize consent and withdrawal procedures, identify risks and inclusion criteria, set a retention/deletion policy, determine access controls, and freeze the study protocol. Any user-facing model or camera statement must avoid implying reliable emotion diagnosis.

## 5. Results

### 5.1 B/C deterministic rehearsal

The versioned rehearsal processed 20 turns: 10 in B and 10 in C. The B turns produced no clarifications or repairs; the C turns produced two clarifications and four repairs, matching the fixed profile's intended events. All 20 turns produced expected gestures and completed simulated motion, with linked speech and controller export records. Median backend response time was 0.52 ms in B and 0.61 ms in C; median Webots queue-to-start was 116.5 ms and 232.5 ms respectively. These response measurements describe a deterministic local rehearsal and should not be compared directly with the Qwen benchmark's multi-second response times.

### 5.2 Reference benchmark and timing

In the 13 December reference run, Webots completed all 40 selected clips. Correct delivery matched the target expression in 24 cases (60%). Robot-expression macro-F1 was 0.626. The provisional user-affect label matched 24 cases, with macro-F1 0.645. Clarification agreed on 38 cases and repair on 39. There were zero recorded trial errors and model fallbacks. All 16 expression misses selected Neutral in this run. Many occurred in indirect Surprise and Excitement cases.

| Timing measure in the 13 December run | Observations | Median (ms) | 95th percentile (ms) |
| --- | ---: | ---: | ---: |
| Backend response | 40 | 3,698.6 | 4,940.7 |
| Instrumented browser speech start to observed motion start | 40 | 223.5 | 437.0 |
| Server Webots queue to motion start | 40 | 144.5 | 275.0 |
| Webots clip duration in simulator time | 40 | 672.0 | 1,600.0 |

### 5.3 Paired affect-policy comparison

The 21 December baseline independently reproduced the reference run's aggregate expression delivery score. The revised policy delivered the intended expression in six additional cases, a difference of 15 percentage points on this profile. One additional Surprise case and five additional Excitement cases matched. No case that was delivered correctly in the paired baseline became incorrect in the revised run. Clarification agreement declined by one case and repair stayed unchanged. Controller completion remained 40 of 40 in each run.

![Correctly delivered expressions by authored target on the paired 21 December runs. Each expression has eight cases.](overleaf/figures/paired-expressions.png)

| Measure | Paired baseline | Revised policy |
| --- | ---: | ---: |
| Correct expression delivered | 24/40 (60%) | 30/40 (75%) |
| Robot-expression macro-F1 | 0.626 | 0.744 |
| Clarification agreement | 38/40 | 37/40 |
| Repair agreement | 39/40 | 39/40 |
| Completed Webots clips | 40/40 | 40/40 |
| Median backend response time | 2,330.4 ms | 2,682.9 ms |

The revised policy still missed three Joy, three Concern, and four Surprise cases. The timing figures in this table describe the separate paired runs. A single observed difference in runtime does not identify a causal latency cost of the policy.

### 5.4 Software verification and gesture-evaluation rehearsal

At application revision `c53608c`, 132 backend tests, all 36 Chromium tests, and the production frontend build passed. The browser tests used virtual media and instrumented speech. Earlier multimodal checks exercised device selection, track cleanup, score gating, and fallback when the external face-model assets could not be loaded. The tests verify specified branches of the implementation. Successful on-device visual inference and actual microphone and speaker performance require target-device checks.

The blind gesture-evaluation workflow was rehearsed with synthetic responses at the gesture-study revision `7164b6b`. Four complete eight-trial runs exercised 64 recorded Webots clip playbacks. The verification covered matching of second clips to the assigned strategy, resume after reload, an injected media error, and CSV and JSON agreement. This rehearsal establishes that the study software can deliver and record both strategies.

### 5.5 Browser acceptance rehearsal on Azure

Two CSV exports from the Azure deployment recorded runs of *gesture-repair-rehearsal-v1* with the same stimulus manifest. The second export repeated all nine records in the first export and added one complete eight-trial run. Deduplication by run and trial yielded two complete runs and one run that recorded a failure on the first clip and contained no emotion responses. The complete runs each saved all 16 labels and recorded no playback failures. The exports do not identify the codec or record whether the MP4 fallback was selected.

| Outcome | First completed run | Second completed run | Total |
| --- | ---: | ---: | ---: |
| Completed paired trials | 8 | 8 | 16 |
| Saved emotion labels | 16 | 16 | 32 |
| First labels matching the intended emotion | 6/8 | 6/8 | 12/16 (75.0%) |
| Second labels matching the intended emotion | 5/8 | 6/8 | 11/16 (68.75%) |
| Incorrect first label followed by a correct second label | 0/2 | 0/2 | 0/4 |
| Correct first label followed by an incorrect second label | 1/6 | 0/6 | 1/12 |

Eleven pairs matched the intended emotion at both stages. The same three-quarter-view Concern pair was labelled Surprise at both stages in both completed runs. The early front-view Joy clip was labelled Unclear twice in the first completed run and Surprise once in the second. These recurring confusions identify stimuli to inspect before freezing a study pack. Of the 16 second clips, 12 were matched fillers, two followed the fixed-alternate rule after an incorrect answer, and two used fallbacks. The two runs contain repeated stimuli and provide descriptive acceptance evidence. They cannot establish a repair-strategy effect or estimate recognition accuracy in a participant population.

## 6. Discussion

### 6.1 RQ1: multimodal integration and privacy

The prototype demonstrates a concrete integration path for text, transcribed voice and an optional local visual cue. It uses explicit opt-in for visual analysis, disposes of camera streams when controls close, and keeps raw frames in the browser. The server stores derived cue/score fields rather than images. Voice has a different boundary: recordings are transmitted to the transcription server, so cloud hosting moves audio off-device even though the application does not persist it. The implementation therefore supports a limited data-minimization claim, not a blanket claim that all modalities remain local.

The face classifier computes simple averages over selected blendshapes and uses fixed thresholds. Its scores are heuristic outputs and are not calibrated probabilities. The feature's tests establish that the code maps selected synthetic blendshape values to labels as designed; they do not establish psychological validity, robustness to lighting or camera position, demographic fairness, or user acceptance.

### 6.2 RQ2: affect, clarification and repair conformance

The paired increase from 24 to 30 correctly delivered expressions was concentrated in indirect anticipation and surprise cases, which were the intended targets of the revision. The decline in clarification agreement illustrates a trade-off when the policy commits to an affect label more readily. The comparison holds the deployed model constant, so it measures the effect of the revised combined policy. A matched comparison with a rules-only provider would be required to estimate the model’s independent contribution.

The 20-turn rehearsal shows that B and C software paths can preserve condition ordering and exercise repair logic. Because its dialogue is deterministic and prompts are fixed, it provides no evidence that adaptive interaction improves perceived appropriateness or trust.

### 6.3 RQ3: simulated motion and timing

All 40 selected clips completed in each recorded benchmark run. Expression delivery remained imperfect even when controller completion was universal. Browser observation, server queueing, and simulator time are linked but distinct. Acoustic onset, perceived synchrony, and physical-robot latency require their own measurements.

### 6.4 Overall contribution

The main contribution is an integrated and testable simulation workflow with explicit uncertainty and modality boundaries. It supports future controlled studies by freezing scenarios, logging condition and controller events, and separating mock, simulated and physical execution. Its central result is that 40 of 40 motions can complete while the intended expression is delivered in only 24 or 30 cases, depending on the policy. Future evaluation should therefore keep interpretation quality, motion delivery and subjective human response as separate outcomes.

## 7. Limitations

1. **Synthetic prompts:** the 40 benchmark items are authored English examples, not a naturalistic or independently labelled corpus.
2. **Limited repetition:** the reference run and two paired runs provide descriptive evidence. Repeated trials across seeds, model settings, independently annotated cases, and other environments are needed to assess stability.
3. **Limited classes and policy:** the prototype uses a small fixed mapping and conservative affect rules. Its performance is specific to the expression vocabulary and scenario distribution tested.
4. **No recruited participants:** the two completed acceptance runs provide descriptive gesture labels. There are no participant ratings of appropriateness, naturalness, trust, engagement, intelligibility or perceived synchrony.
5. **No validated multimodal recognition:** webcam blendshapes are heuristic; RMS energy is not prosody-based emotion recognition; no cross-modal human-label study has been conducted.
6. **Deployment dependence:** model loading depends on network-accessible pinned assets unless packaged locally. Device permissions, secure-origin behaviour, cloud audio processing and accessibility require target-environment checks.
7. **Timing validity:** instrumented browser speech events and simulator clocks are not equivalent to real audible speech or human perception.
8. **Hardware boundary:** physical NAO movement and other vendor adapters have not been validated. The current NAOqi path is read-only and physical motion remains disabled.
9. **Security and data governance:** the development system is not automatically suitable for public deployment or participant data. Authentication, authorization, retention, backup and threat-model checks are deployment gates.
10. **Scope of software tests:** automated tests demonstrate specified software behaviour in a controlled environment; they do not establish real-world safety or effectiveness.

## 8. Conclusion and future work

EMORA-NAO 2.0 delivers a traceable route from LLM-assisted dialogue to emotional gestures on a simulated NAO V5. The model contributes a reply and provisional affect interpretation within a policy that handles uncertainty and keeps motion commands restricted to reviewed gestures. The application preserves the selected expression and simulated completion as independent outcomes. This makes errors observable at the correct point in the pipeline.

With the local Qwen model and the gesture library held fixed, the revised policy improved correct expression delivery from 24 to 30 of 40 paired cases. Most gains came from anticipation cases. Clarification agreement fell by one case, repair agreement was stable, and the simulated controller completed all motions. The evidence supports a functional engineering contribution for the chosen Webots workflow and test profiles.

The next technical comparison can hold the scenarios and gesture vocabulary fixed while comparing LLM-assisted and rules-only selection. The observer study should first review the Concern and Joy clips flagged in the acceptance rehearsal. It can then isolate the value of a viewer’s first guess by comparing an independently calibrated fixed alternate against a confusion-specific alternate. Its evaluation should use approved participant procedures, a frozen stimulus pack, balanced assignment, and a stated handling of missing responses. A later physical NAO replication would require separate hardware validation and supervision.

## References

1. Breazeal, C. (2003). Toward sociable robots. *Robotics and Autonomous Systems, 42*(3–4), 167–175. https://doi.org/10.1016/S0921-8890(02)00373-1
2. Dautenhahn, K. (2007). Socially intelligent robots: Dimensions of human–robot interaction. *Philosophical Transactions of the Royal Society B: Biological Sciences, 362*(1480), 679–704. https://doi.org/10.1098/rstb.2006.2004
3. Barrett, L. F., Adolphs, R., Marsella, S., Martinez, A. M., & Pollak, S. D. (2019). Emotional expressions reconsidered: Challenges to inferring emotion from human facial movements. *Psychological Science in the Public Interest, 20*(1), 1–68. https://doi.org/10.1177/1529100619832930
4. D’Mello, S. K., & Kory, J. (2015). A review and meta-analysis of multimodal affect detection systems. *ACM Computing Surveys, 47*(3), Article 43. https://doi.org/10.1145/2682899
5. Goodrich, M. A., & Schultz, A. C. (2007). Human–robot interaction: A survey. *Foundations and Trends in Human–Computer Interaction, 1*(3), 203–275. https://doi.org/10.1561/1100000005
6. Picard, R. W. (1997). *Affective computing*. MIT Press.
7. Clark, H. H., & Brennan, S. E. (1991). Grounding in communication. In L. B. Resnick, J. M. Levine, & S. D. Teasley (Eds.), *Perspectives on socially shared cognition* (pp. 127–149). American Psychological Association. https://doi.org/10.1037/10096-006
8. Schegloff, E. A., Jefferson, G., & Sacks, H. (1977). The preference for self-correction in the organization of repair in conversation. *Language, 53*(2), 361–382. https://doi.org/10.2307/413107
9. Skantze, G. (2021). Turn-taking in conversational systems and human-robot interaction: A review. *Computer Speech & Language, 67*, Article 101178. https://doi.org/10.1016/j.csl.2020.101178
10. International Organization for Standardization. (2019). *Ergonomics of human-system interaction—Part 210: Human-centred design for interactive systems* (ISO Standard No. 9241-210:2019). https://www.iso.org/standard/77520.html
11. National Institute of Standards and Technology. (2023). *Artificial Intelligence Risk Management Framework (AI RMF 1.0)* (NIST AI 100-1). https://doi.org/10.6028/NIST.AI.100-1
12. Association for Computing Machinery. (2018). *ACM Code of Ethics and Professional Conduct*. https://doi.org/10.1145/3274591
13. Coulson, M. (2004). Attributing emotion to static body postures: Recognition accuracy, confusions, and viewpoint dependence. *Journal of Nonverbal Behavior, 28*, 117–139. https://doi.org/10.1023/B:JONB.0000023655.25550.be
14. Beck, A., et al. (2013). Interpretation of emotional body language displayed by a humanoid robot: A case study with children. *International Journal of Social Robotics*, 325–334. https://doi.org/10.1007/s12369-013-0193-z
15. Rigat, M. L. G. (2025). *Social presence and emotional interaction: Comparing NAO robot and its digital twin* [Master’s thesis, University of Milan]. https://github.com/matteorigat/NAO/blob/master/Thesis_Rigat_Matteo_PDF_A.pdf
16. Sabour, S., Liu, S., Zhang, Z., Liu, J., Zhou, J., Sunaryo, A., Lee, T., Mihalcea, R., & Huang, M. (2024). EmoBench: Evaluating the emotional intelligence of large language models. *Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, 5986–6004. https://doi.org/10.18653/v1/2024.acl-long.326
17. Ichter, B., Brohan, A., Chebotar, Y., et al. (2023). Do as I can, not as I say: Grounding language in robotic affordances. *Proceedings of the 6th Conference on Robot Learning*, PMLR 205, 287–318. https://proceedings.mlr.press/v205/ichter23a.html
18. Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. *Proceedings of the 34th International Conference on Machine Learning*, PMLR 70, 1321–1330. https://proceedings.mlr.press/v70/guo17a.html
19. Driess, D., Xia, F., Sajjadi, M. S. M., et al. (2023). PaLM-E: An embodied multimodal language model. *Proceedings of the 40th International Conference on Machine Learning*, PMLR 202, 8469–8488. https://proceedings.mlr.press/v202/driess23a.html
20. Hu, H., You, L., Xu, H., Wang, Q., Yu, F. R., Ma, F., Cheng, Z., Lian, Z., Zhou, Y., & Cui, L. (2026). EmoBench-M: Benchmarking emotional intelligence for multimodal large language models. *Proceedings of the 34th ACM International Conference on Multimedia*, 3190–3199. https://github.com/Emo-gml/EmoBench-M
21. Yang, A., et al. (2025). *[Qwen3 technical report (arXiv:2505.09388)](https://arxiv.org/abs/2505.09388)*.

## Appendix A. Reproducibility artifacts

- [Condition C benchmark profile](emotion_benchmark_v1.json) and [B/C deterministic rehearsal profile](pilot_profile.json).
- Reference benchmark in [CSV](results/nao-expression-benchmark-v1.csv) and [JSON](results/nao-expression-benchmark-v1.json).
- Paired rerun artifacts for the [baseline policy](results/nao-expression-paired-baseline.json) and [revised policy](results/nao-expression-paired-revised.json), with the change description in [pull request 15](https://github.com/hussnaingujjar733/emora-nao/pull/15).
- [Benchmark procedure](EMOTION_BENCHMARK.md), [B/C pilot report](PILOT_RESULTS.md), and [pilot runbook](PILOT_RUNBOOK.md).
- Proposed [interaction protocol](PROTOCOL.md) and [gesture repair workflow](GESTURE_REPAIR_STUDY.md).
- Browser acceptance evidence: two development CSV exports, deduplicated by run and trial, for profile `gesture-repair-rehearsal-v1`. Section 5.5 reports aggregates. The raw exports were retained separately.

For the literature review, the reference details for EmoBench were checked against the ACL Anthology source catalogue. SayCan, PaLM-E and the calibration paper were checked against PMLR proceedings records. The project-maintained citations for EmoBench-M and Qwen3 were checked in their official repositories. The Rigat thesis was consulted directly for the embodiment comparison and its account of earlier NAO work.

The original and paired benchmark reports record the same SHA-256 fingerprint for the frozen stimulus profile. The JSON artifacts also preserve timestamps, model and browser identifiers, condition, per-case outcomes, and timing samples. The links above are relative to the repository's `thesis/` directory.

## Appendix B. Future participant study

- Supervisor approves the final research question, conditions and frozen protocol.
- Institutional ethics review is approved before recruitment or participant data collection.
- Consent, withdrawal, accessibility, debriefing and incident procedures are approved.
- Sample size and paired-analysis plan are justified and written before data collection.
- Validated rating instruments and scoring rules are selected and cited.
- Inclusion/exclusion, missing-data and technical-failure handling are prespecified.
- Audio/video processing, network destination, derived data, retention and deletion are disclosed.
- HTTPS, authentication, researcher access control, backup and deployment threat model are tested.
- Device acceptance is completed on the actual participant hardware and browser.
- Any physical NAO study has separate lab approval, robot-specific validation and emergency-stop testing.
