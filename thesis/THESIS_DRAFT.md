# EMORA-NAO 2.0 — LLM-Assisted Emotional Expression on a Simulated NAO

## Abstract

A social robot must select an expression that fits a conversation and execute it in a way that can be observed and evaluated. This thesis presents EMORA-NAO 2.0, a browser-based system that combines a local language model with an uncertainty-aware policy and a reviewed gesture library for a Webots NAO V5. The model contributes dialogue and provisional affect interpretation. A local policy resolves competing cues and maps the resulting robot expression to an approved gesture. The Studio records model decisions and simulator acknowledgements separately. Optional speech transcription and browser-local visual cues provide additional inputs with different data-handling boundaries.

The technical evaluation used a 20-turn deterministic rehearsal and a frozen 40-case benchmark with local Qwen3 0.6B. The reference benchmark delivered the intended expression in 24 of 40 cases. A later paired rerun of the same benchmark compared baseline and revised affect policies while holding the model and gesture library fixed. Correct expression delivery increased from 24 to 30 cases. Clarification agreement decreased from 38 to 37 cases and repair agreement stayed at 39. Webots completed every queued benchmark motion in both paired runs. Across three manual dialogue comparisons, B and C recorded local model inference, C recorded three conversation repairs and two clarifications, and 44 of 45 turns recorded playback completion. Two completed browser acceptance runs saved 32 gesture labels and identified recurring confusions for clip calibration. The findings establish software performance on authored scenarios and workflow feasibility during rehearsal. Recognition and gesture-repair effects in recruited observers remain unmeasured.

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

### 1.4 Scope and contributions

The thesis contributes three deliverables. The first is a browser-based simulation system that combines a local language model with an explicit expression policy and separates interpretation from motion execution. The second is a versioned evaluation workflow with authored test cases, matched baseline and revised-policy runs, and case-level artifacts that can be audited after the experiment. The third is a two-stage observer workflow with an independent calibration plan and an explicit fixed-alternate comparison. The first two were evaluated in software. The observer workflow was exercised during development, and its comparative effect remains a question for the approved study.

The remainder of the manuscript reviews the evidence behind the design, describes the implementation and evaluation methods, reports observed outcomes, and discusses how far those outcomes can support the research questions. The appendices identify the artifacts needed for replication and the remaining conditions for participant work.

## 2. Literature review

### 2.1 Scope and approach

This focused narrative review asks what evidence is needed to show that a conversational robot can select a contextually appropriate expression, deliver the associated motion, and recover when viewers misread it. It draws on six bodies of work: socially interactive robots, affect inference, robot language models, conversational repair, the perception of humanoid movement, and responsible evaluation. Foundational work defines what each construct means. Recent empirical work and benchmarks show how those constructs have been operationalised and where results depend on the task or population.

The review prioritises studies with a described stimulus, evaluation task, or intervention and a clear outcome. Standards and documentation frameworks supplement the empirical literature where the question concerns governance. Bibliographic metadata was checked against proceedings records, author-maintained records, or previously accessible research materials as documented in Appendix A and the linked reference audit. This is a question-driven synthesis with no claim of exhaustive coverage or pooled effects.

### 2.2 Socially interactive robots and levels of evaluation

Breazeal [1] describes sociability as a property of the interaction loop, in which signals both shape and respond to the human partner's behaviour. Dautenhahn [2] broadens that position by asking how much social intelligence the robot needs for a particular role and interaction context. Goodrich and Schultz [5] provide a field-level taxonomy of HRI in which autonomy, the interaction medium, and the task affect what counts as success. These contributions motivate a distinction between the performance of an autonomous behaviour and the outcome of an encounter. Their broad categories guide design. A specific study still needs to operationalise a construct such as emotion legibility or perceived appropriateness.

Amirova et al. [22] map a decade of NAO research through a scoping review. The breadth of applications explains the value of NAO as a common platform, while differences in users, interaction settings, and outcomes limit any single estimate of effectiveness. Embodiment comparisons illustrate those differences. Li et al. [24] compared real-world and virtual-reality interaction using interpersonal distance and discomfort. Esterwood et al. [23] synthesised evidence on collocation and outcomes including social presence and engagement. Rigat [15] discusses these studies alongside emotion labelling on a matched digital counterpart. The studies are informative at different levels. An effect on proxemics can coexist with a small observed difference in forced-choice labels, and pooled social-presence findings cannot establish how viewers interpret a specific Webots clip.

Chang et al. [25] tested question answering with and without human–LLM collaboration. They found that the model-alone score did not reliably predict joint performance on their tasks. This is evidence from text-based collaboration; it does not measure robot embodiment or emotion perception. Its relevance here is methodological. A system-only benchmark and an observer study expose different failure modes, even when both use fixed cases.

The contrast between Li et al. [24] and Rigat [15] illustrates why the medium and the dependent variable must be considered together. Proxemics requires a participant to position themselves in a shared or represented space. Distance can reflect comfort, perceived reach, or how movement is controlled in the virtual environment. Rigat asks viewers to choose an emotion from a response set after an expression. A screen can preserve enough posture information for that task while providing a different experience of proximity. Esterwood et al. [23] add breadth by bringing multiple embodiment comparisons together, but a pooled result inherits the variation in how the underlying studies define an embodied encounter and measure social response. These three designs support different inferences, so their findings can coexist without establishing that virtual and physical NAO interactions are interchangeable.

Chang et al. [25] similarly shift the unit of analysis from a model answer to a human–AI exchange. A participant in ChatBench can challenge a response and add information that an isolated benchmark withholds. In the proposed silent-gesture task, the observer's first label plays a more restricted role. It can affect the robot's next clip, while the interaction excludes speech and explanations. This restricted feedback makes the influence of the first label testable. It also narrows interpretation of the result to visual recognition and recovery. Claims about joint task performance or how natural EMORA feels in live dialogue would require an interactive design with measures adapted to those outcomes.

**Gap and EMORA contribution.** A completion log cannot establish whether a gesture was appropriate to the conversation or what a viewer saw in it. EMORA separates expression selection against authored targets, simulated execution against controller events, and expression legibility against independent observer labels. The first two constitute the technical evaluation. The third is a separate observer outcome with a narrower scope than social presence or engagement.

### 2.3 Affect inference and multimodal uncertainty

Picard [6] establishes the broader problem of representing and responding to affective signals. Barrett et al. [3] examine the evidential step from an observable facial movement to an emotion category. Their review identifies substantial variation across situations and people, which weakens the assumption that a fixed facial configuration can identify a person's internal state. D'Mello and Kory [4] investigate an adjacent question by surveying and meta-analysing multimodal detection systems. Their results concern performance relative to single modalities in studied datasets. Together the reviews imply that signal fusion can improve classification in a test distribution while the construct validity of its labels, especially for a new population or context, still needs separate evidence.

GoEmotions [26] labels about 58,000 English Reddit comments with 27 categories and Neutral. Its scale supports fine-grained comparisons, but isolated written comments omit prosody, gaze, and the previous turns available to an interaction partner. MELD [27] provides audio, visual and text signals for approximately 13,000 utterances from 1,433 multi-party dialogues in a scripted television series. This makes surrounding turns and modalities available. The actors, editing, and recording conditions differ from spontaneous conversation with a robot. A model that matches annotators in either dataset has demonstrated agreement with those annotations under a specific stimulus design. That agreement does not reveal the speaker's unobserved affect.

Deas et al. [28] evaluate affect vocabulary using identification, expression, and verification in English and Spanish. The tasks separate recognising an implied state, generating language expressing that state, and deciding whether a term denotes one. Cross-task performance can differ, which matters when a plausible model reply accompanies an incorrect affect label. Guo et al. [18] evaluate confidence calibration in supervised classifiers. Their results establish why confidence and empirical correctness should be compared on held-out data, while leaving the calibration of EMORA's model and heuristics an open question.

The difference between GoEmotions [26] and MELD [27] is more than the number of modalities. GoEmotions permits fine-grained distinctions across a large corpus of written language. MELD preserves who spoke and what happened around an utterance, giving a system access to cues that help interpret references, reactions and mixed affect. The labels also depend on different annotation tasks and stimulus populations. A comparison of two published scores would therefore confound input modalities with label definitions, context and sample composition. D'Mello and Kory's synthesis [4] motivates a cleaner comparison for this project: hold the spoken or typed content fixed and vary which cues a system receives. Barrett et al. [3] add a separate validity check: agreement with a rater's facial interpretation tells us how a signal was read, while the participant's self-report is a distinct source of evidence.

Deas et al. [28] show why benchmark targets need to distinguish interpretation from production. A response can describe an appropriate supportive action while misidentifying the affect implied in the prompt. Guo et al. [18] address a further, orthogonal question: when a classifier assigns a score, how often does its prediction turn out to be correct at that score? For EMORA, calibration of an affect label would require a target definition, a labelled dataset, and a score associated with that exact task. Confidence about the interpretation of a user's state, suitability of the robot's response, and recognition of the resulting movement therefore need their own observations. One score for the whole chain would hide cases in which one stage succeeds and another fails.

**Gap and EMORA contribution.** Existing datasets provide annotations for evaluating specified inputs; they do not justify merging lexical prediction, acoustic energy and facial movement into one confidence score for NAO users. EMORA treats user affect as provisional. A clear textual self-report takes precedence, a coarse facial cue can trigger clarification in the eligible Condition C route, and RMS voice energy is recorded as an acoustic measurement. Speech transcription introduces another failure point, including possible loss of affect-relevant words. A later modality study would need matched utterances, independent labels, and separate reporting of transcription errors, cue disagreements, and clarification outcomes.

### 2.4 Language models, emotion benchmarks and robot action

EmoBench [16] separates emotional understanding from emotional application in 400 authored English and Chinese scenarios. It asks whether a model can identify and reason about an emotion and whether it can respond appropriately in a specified dilemma. ESC-Eval [32] shifts from item-based evaluation to simulated multi-turn emotional support and uses human annotation of generated dialogues. It captures interaction across turns, but the simulated role and annotation rubric are parts of the measurement. They do not measure clinical outcomes or the legibility of an embodied response. EmoBench-M [20] broadens the stimulus to dynamic audio, video, and text, addressing a limitation of text-only tasks. Its results describe multimodal model performance on defined scenarios. EMORA's facial cue and transcription pipeline do not implement a comparable multimodal model.

Robotic grounding studies tackle a complementary problem. SayCan [17] combines language reasoning with skill feasibility for a mobile manipulator. This preserves a role for independently implemented skills. PaLM-E [19] incorporates encoded sensory information into a language model and evaluates embodied reasoning and manipulation-related tasks. Its learned sensor representations address a different question from whether a preset gesture communicates Concern to a viewer. RT-2 [29] instead represents robot actions as tokens and trains an end-to-end vision–language–action model. OpenVLA [30] follows this general direction with an open, fine-tunable model and evaluates manipulation across tasks and robot embodiments. Openness improves access to the demonstrated model, but still leaves the need to validate an action representation, task and hardware boundary for any new application. Task success in those papers measures achieved actions under their conditions. It cannot serve as a score for social appropriateness.

Billing et al. [31] provide a closer precedent by discussing language models in HRI in a short conference companion contribution. The source supports the relevance of putting language generation into a robot interaction loop. Its scope provides limited evidence about the effect of emotion-specific motion. The Qwen3 technical report [21] identifies the model family used for the project. Its model-level evaluation does not substitute for testing the local quantized build with EMORA's prompts, policy, and motion vocabulary.

EmoBench, ESC-Eval and EmoBench-M successively change what the evaluation exposes [16, 20, 32]. Authored scenarios make it possible to reason about why a model chose a response and compare answers on identical inputs. Multi-turn role play can expose effects of repetition, delayed clarification, and inconsistency that a single item misses. An audiovisual benchmark can then reveal cases in which speech or movement changes the interpretation of written dialogue. Each added signal or interaction step also changes what drives the score. For example, a system can benefit from a high-quality role simulation in an emotional-support benchmark or from clearer acoustic cues in a multimodal item. An EMORA comparison that changes the prompt, gesture library and provider together would likewise make a gain difficult to attribute. Holding the model and motion vocabulary fixed in the paired comparison isolates the revised policy package. It does not isolate a single rule in that package.

SayCan and the vision–language–action systems make different parts of the path auditable [17, 29, 30]. SayCan can score task relevance and skill feasibility separately because the skill is an identifiable action. RT-2 and OpenVLA place the action representation inside a learned system that maps perception and instructions to control. Their approach is valuable when a robot must generalise beyond preset behaviours, but task success is the principal basis for interpreting that gain. In the current HRI study, the gesture identity is itself an experimental control. Reusing the same reviewed clip makes it possible to inspect recognition errors without a change in the generated trajectory between runs. Adopting the idea of bounded skill selection preserves that control. A future study of generated motion would need to record the motion actually shown and account for variation between generated samples.

**Gap and EMORA contribution.** An affect benchmark can evaluate reasoning without testing execution, and a robotic action benchmark can evaluate execution without testing emotional meaning. EMORA connects these layers through a structured dialogue result, a separate policy, and a reviewed gesture registry. Holding the model and motion vocabulary fixed in the paired benchmark makes the comparison interpretable as a change in the combined affect policy. A further rules-only ablation with identical prompts, cases, and gestures is needed to estimate the language model's incremental effect. Observer data would then address a different question about what was communicated.

### 2.5 Grounding, turn-taking and two forms of repair

Clark and Brennan [7] describe grounding as building enough mutual understanding for the current purpose. Their analysis makes the medium important because the costs of producing, noticing and repairing a contribution differ across media. Schegloff et al. [8] analyse the organisation of repair and the tendency to make self-correction possible. “Preference” here describes conversational organisation. It does not imply a participant's rating of an automated clarification. Skantze [9] connects conversational timing, turn-taking and interruption to dialogue systems. In EMORA these mechanisms are observable as software events. Whether the pause and clarification felt appropriate remains a separate interaction outcome.

Rahmani et al. [33] show that clarification datasets differ in source domains, prompts and scoring, which makes reported gains difficult to compare directly. Zhang et al.'s CLAMBER [34] separates recognising an ambiguous information need from producing a clarification and finds limitations in both, even when models receive additional prompting. Suri et al. [35] give uncertainty a more structured treatment by representing ambiguity over tool parameters and estimating how much a question could disambiguate a task. That approach can identify missing slots where success is defined by a valid invocation. Affective utterances can remain ambiguous after one answer, and a human correction can change the relevant context rather than fill a predefined slot.

Peng et al. [36] address an earlier failure in spoken dialogue by distinguishing several speech-recognition error types before selecting a clarification. This contrasts productively with studies that begin after the intended text is available. If a recogniser deletes a negation, a language-model confidence score may remain high for the wrong transcription. A diagnostic system trained to identify input failures could ask for repetition. When the transcription is correct yet affect remains ambiguous, a request to clarify feelings serves a different purpose. EMORA records clarification and subsequent repair but has no trained cause-aware speech diagnosis.

Clark and Brennan's grounding account [7] and the repair sequences described by Schegloff et al. [8] put different emphasis on what happens after trouble. Grounding concerns reaching sufficient understanding for the current purpose. Repair analysis also asks who notices a problem, who initiates its resolution, and whether the original speaker has a chance to correct it. CLAMBER [34] can expose a system that answers without recognising an ambiguous need, and Suri et al. [35] give the system a way to ask a more informative question about a missing parameter. Neither task, on its own, shows whether an automated question gives a user space to correct a sensitive interpretation. A lower clarification count, for instance, could reflect a clearer initial exchange or an overly confident system that silently takes the wrong path.

Peng et al. [36] make a related distinction upstream. A cause-aware system can respond differently to uncertain audio and an intact but semantically underspecified utterance. This yields concrete alternatives for evaluating the same observed outcome. A failed correction might follow a missing word, an incorrect initial inference, or a lag that caused the user to interrupt, which connects the speech error analysis to Skantze's timing account [9]. Those failure modes require independent records if they are to be diagnosed. In the silent task the first label is already available in a structured form and timing is fixed with the clip. This removes speech recognition from the comparison, allowing the study to isolate whether the information in the first label changes the value of the second stimulus.

**Gap and EMORA contribution.** Dialogue repair changes the system's interpretation of a user's turn. Gesture repair changes a later movement after an observer reports what an earlier movement conveyed. Few conclusions can be carried directly from tool-parameter clarification to repeated gesture perception. EMORA makes the two operations independently measurable. Dialogue uses authored clarification and correction flags. The proposed visual comparison uses a fixed alternate or a confusion-specific alternate, keeps the intended emotion constant, and measures recovery following a named first misreading.

### 2.6 Expressive posture, camera viewpoint and simulation

Coulson [13] relates emotion attribution to the geometry and viewpoint of static body postures. A still pose can reveal that oblique and frontal views expose different cues; it cannot tell whether an earlier or later motion accent alters the meaning of an animated sequence. Beck et al. [14] address children's interpretation of humanoid body language and provide a more direct precedent for robot stimuli. As discussed in Rigat's review [15], their work highlights the sensitivity of interpretation to posture details. That observation does not determine which head or arm positions will be legible for EMORA's categories on a browser display. English et al. [39] evaluate expressive humanoid gestures with a healthy-subject pilot intended to inform work with children with autism. Its pilot setting supports developing stimuli. Generalisation to the intended population requires a dedicated study. Consoli et al. [40] add a recent child-centred humanoid case study. That study and the earlier pilot both concern selected stimuli and cohorts, which makes the test setting central to interpreting accuracy. Neither design addresses recovery after a specific misreading.

Cohen et al. [38] examine facial and bodily channels in a short HRI study of children's emotion recognition. Häring et al. [37] create robot expressions with movement, sound and eye colour. Rigat [15] reports that movement performed well as a single cue in the latter work, while the usefulness of eye colour depended on the emotion. These studies motivate controlling which cues are available. The EMORA observer task starts with silent clips and matched framing so speech, wording, and voice quality cannot explain recognition differences. A separate audiovisual study could compare gesture timing while holding the spoken line and body motion constant. It would measure perceived synchrony or appropriateness in addition to label agreement.

Rigat [15] compares physical NAO and an aligned Unity representation using 12 gestures and 24 observers in a within-participant design. The thesis reports 77.8% and 75.7% recognition, respectively, and a paired comparison of *t*(23) = 0.44 and *p* = .66. A non-significant difference leaves the range of plausible embodiment effects open. Formal equivalence requires a predeclared margin and sufficient precision. Those stimuli were different from the clips tested here, and a virtual-to-physical comparison does not address what happens when the same observer receives a second expression. Judd et al. [46] discuss the dependence that arises when multiple participants are exposed to the same stimuli. Applied here, a participant-level comparison answers a question about the tested pack. A claim that generalises to new gestures also needs stimulus variation and a design that reflects it.

The motion literature implies competing explanations for improvement on a second clip. The observer may benefit simply from having another chance to inspect the intended posture. An alternate might also be easier to recognise in general, independently of the observer's particular error. The confusion-specific account is narrower. It predicts value from selecting an alternate that distinguishes the intended emotion from the *reported* competing label. The static posture findings in Coulson [13] make viewpoint a plausible moderator, while the channel comparisons discussed by Häring et al. [37] suggest that an added sound could resolve uncertainty through a different route. The fixed-alternate condition therefore needs an alternate supported by calibration, while shot framing and audio remain matched. Even under those controls, an observed difference estimates the benefit of the complete selection strategy for the tested pack.

The study of physical NAO and Unity by Rigat [15] illustrates the value of a within-observer contrast because each participant contributes data to both conditions. Judd et al. [46] identify the complementary problem that results may be driven by the particular stimuli everybody saw. An observer-paired contrast here can reduce variation due to differences in label use, but it does not turn a single Joy clip viewed many times into independent evidence about all Joy movements. The pack, clip identities and camera views need to remain traceable, along with which errors were eligible for recovery in each strategy. In particular, if initial recognition is very high, there will be few eligible first errors. A small or imprecise repair effect could then reflect limited opportunities to observe recovery, so repair outcomes need to be reported alongside first-clip accuracy and both denominators.

**Gap and EMORA contribution.** The relevant unresolved comparison is whether a second movement selected to address a specific wrong label yields greater recovery than a well-chosen fixed alternate. Independent calibration should identify recurring confusions and choose both alternates before the main study. Both strategies should receive comparable initial stimuli, timing, view, response choices and exposure. Report initial recognition by view, named misreadings eligible for recovery, unclear labels, and playback failures. Fixed strategy controls for seeing a second clip. The project implements the two-stage workflow and documents rehearsal observations; the calibrated strategy comparison remains open.

### 2.7 Human-centred and responsible evaluation

ISO 9241-210 [10] emphasises iterative evaluation with users in their context of use. NIST's AI RMF [11] structures risk management across governance, measurement, and response. The ACM Code of Ethics [12] addresses responsibilities such as avoiding harm and respecting privacy. These three sources guide the design and approval process. Their application to an interface supplies no empirical measure of its accessibility or ethics status. Consent, private hosting, and a data-handling plan require separate institutional review.

Bender and Friedman [41] propose recording who contributed language data and how it was collected so generalisation claims can be interpreted. Mitchell et al. [43] propose documenting model purpose, evaluation conditions, and relevant performance breakdowns. A model card helps audit a model choice. It cannot document an end-to-end deployment with a new transcriber, prompt and gesture policy by itself. Gender Shades [42] illustrates the risk of averages hiding subgroup differences in a facial analysis task. It studied gender classification; its reported error rates do not describe facial affect inference. Its implication here is to avoid assuming that untested demographic groups, camera positions or lighting share the same performance.

Gros et al. [44] evaluate whether conversational systems correctly identify themselves as non-human and include a user comparison of responses. A visible robot avatar may reduce identity confusion, but viewers still need to understand when replies are generated, when a camera is being processed, and what the system can infer. Qiu et al. [45] assess dialogue hazards using simulated vulnerable users and an intervention intended to reduce problematic responses. The simulation makes systematic testing possible. It does not demonstrate clinical safety or therapeutic benefit for actual users. EMORA treats emotional expression as an HRI task and has no clinical evaluation.

Bender and Friedman's data statements [41] and Mitchell et al.'s model cards [43] document different points in an evidence chain. A data statement can explain who produced the recordings or labels and under which language and collection conditions. A model card can identify the intended uses and tested limitations of a component. For an observer study built on EMORA, neither record alone explains whether a person could watch a clip, consent to the requested processing, or correct a mistaken interpretation. The deployment record must connect the stimulus and label set to the participant instructions, device conditions and recording policy. This is the operational consequence of the human-centred framing in ISO 9241-210 [10]. An accessibility failure needs both a design response and a record of the outcome it made unavailable.

The disclosure issue in Gros et al. [44] is also distinct from the evaluation of risk in Qiu et al. [45]. Telling someone that a reply is machine-generated answers an identity question. It does not communicate what data is sent to the server or how uncertain a model is about an affect label. Conversely, hazard testing with simulated users can reveal problematic patterns while leaving real-user understanding of the interface untested. In the proposed research, a browser session can disclose the robot and recording boundaries while keeping target labels and strategy assignments blind. These are compatible design choices because a participant can make an informed decision to take part without being told which emotion the experimenter designated for each clip.

**Gap and EMORA contribution.** Development benchmarks can expose some technical failures while leaving accessibility, consent and deployment risks unmeasured. EMORA's design limits physical execution, makes camera use opt-in, keeps raw camera frames in the browser, and retains separately logged technical failures. Before formal data collection, the study must document recruitment, accessibility, data retention and withdrawal, and test the private deployment on the intended browser. A clip that never played provides missing perceptual evidence. It does not belong in the denominator of correctly interpreted movement.

### 2.8 Synthesis and research gap

The literature supports three distinct claims. An authored benchmark can test whether a policy chooses the designated expression. Controller and playback evidence can test whether the specified movement was delivered. An observer study can test how the delivered movement was interpreted. Evidence transfers between these levels only when the relevant task, exposure and measurement are linked and reported.

| Comparison in prior work | Measurement boundary | EMORA research decision |
| --- | --- | --- |
| Face and multimodal affect studies [3, 4, 27, 28] | Agreement depends on inputs, categories and annotation context | Separate provisional affect, selected expression and recognition labels |
| Language-to-action robotics [17, 19, 29, 30] | Success on embodied tasks leaves gesture perception unmeasured | Keep a reviewed registry and score selection and delivery independently |
| Clarification research [8, 33, 34, 36] | Repair of language or transcription has different evidence from gesture perception | Separate conversational correction from observer-informed gesture repair |
| Posture, viewpoint and embodiment [13, 14, 15, 23, 37] | Recognition and social outcomes depend on stimulus, view, task and population | Freeze matched stimuli, balance views and use a fixed-alternate control |
| Data and model documentation [41, 42, 43] | A reported score describes the conditions under which it was obtained | Record population, modality boundaries, technical failures and missing outcomes |

The thesis contribution is a traceable simulated system and a method for testing one precise open question: for a given named misreading, does a confusion-specific alternate improve recovery over a calibrated fixed alternate? This claim is scoped to the stimuli, observers and protocol. A positive result would support the use of first-response information for the tested gestures. Live conversational empathy and physical transfer require different studies. The present thesis reports software and rehearsal outcomes. Independent calibration and participant evaluation are the next evidence needed for the observer comparison.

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

When enabled, Qwen3 0.6B runs through a loopback llama.cpp endpoint. The structured response supplies dialogue and provisional affect information. A direct self-report, explicit correction, contradictory cues, or uncertainty can lead the local policy to override the response or choose clarification. The resulting interpretation is mapped to a robot expression and a registered gesture identifier. The current study workflow requires successful model inference for B and C. An inference failure during a study request stops the session and is logged. Historical benchmark exports retain model fallback fields. The deterministic demo requires explicit opt-in.

For example, a clearly stated worry can produce the robot expression Concern. Relief may map to the Joy motion in the reviewed vocabulary. The logged human-affect and robot-expression labels remain distinct. The browser can coordinate a motion with speech playback, and the Webots controller supplies a separate completion event.

The visual cue is restricted to four coarse categories (joy, sadness, anger, surprise) with a score threshold and separation margin. Repeated detections are used for temporal smoothing. When the score is strong and the text is neutral and unambiguous, a standalone Condition C interaction may ask a neutral clarification. A/B, named scenarios, clear textual affect and corrections take precedence.

### 3.3 Voice and camera data boundaries

The optional webcam uses MediaPipe face-landmarker blendshapes in the browser. Camera frames are not submitted to the API or stored by the interaction event store. A derived label and score may accompany a turn. The initial opt-in downloads a pinned runtime and model asset; real-device inference and the external asset-hosting behaviour require deployment verification.

Voice recordings are sent to the configured transcription endpoint for processing. The application holds audio in memory during the request and does not persist the raw recording or transcript in interaction event records. The response can include normalized RMS energy. A cloud-hosted deployment means the microphone recording leaves the user's device and reaches that server; the browser-local camera guarantee does not apply to voice. A public or participant deployment needs explicit notice, consent, HTTPS, access controls, retention rules and review of provider/configuration.

### 3.4 Robot adapter and safety boundary

The adapter metadata interface describes robot type, capabilities, connectivity and movement approval. Webots continues to use the existing simulator controller and queue. The NAOqi adapter keeps physical movement disabled. Gesture identifiers are allowlisted; arbitrary model-generated joint commands are not part of the interaction contract. A physical NAO test would require the exact model and SDK, a separately reviewed behaviour, supervisor authorization, a tested emergency-stop path, and target-hardware acceptance. No such test is reported here.

### 3.5 Traceability and failure handling

An interaction record identifies the conversation condition, the provider, the provisional affect, and the selected expression. This permits an audit of which policy acted and whether a fallback was used. A playback record belongs to the interaction that requested it. Where Webots is available, a controller job supplies evidence about a specific motion independently of browser speech events. The benchmark reads both paths. For instance, an acceptable dialogue response can coexist with a gesture selection that disagrees with the target, and a correct selection can coexist with a failed motion. Keeping these outcomes separately observable makes both failure patterns recoverable from the exported records.

The observer workflow uses a different record because its unit is a clip trial. Each trial links the intended emotion, assigned strategy, selected clips, and both recorded labels, with a separate playback-failure field. An observer who reports a clip problem contributes evidence about delivery and can continue through the workflow. That event is retained separately from an emotion label so an inability to play a file does not appear as a recognition error.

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

Expression and delivery rates use the 40 attempted benchmark cases as the denominator. Model fallbacks and errors have separate fields. Macro-F1 averages precision–recall F1 across the target classes represented in the profile. It therefore captures changes in class balance among predictions as well as overall agreement. The paired analysis joins the two runs by unique case identifier, verifies that targets and expected policy events agree, and records the four possible transitions in correct delivery. The runs were observed once per revision, in sequence. The analysis reports descriptive differences on the frozen profile and leaves population inference and repeat-run variability for further evaluation.

For clarification and repair, overall agreement includes expected absences. These events are infrequent in the profile, so the results also report how many expected events occurred and how many unanticipated events were emitted. This distinction prevents a high aggregate score from obscuring a missed positive case. Timing summaries use the available observations for each clock and are interpreted within the corresponding run.

### 4.6 Observer rehearsal and planned evaluation

The browser acceptance rehearsal tested playback, progression, recording and export on Azure using the development pack. Exports with the same manifest were reconciled by run and trial. Development answers were used to identify possible stimulus confusions. They were kept separate from the software benchmark and from any future approved study data.

The [silent gesture observer protocol](GESTURE_OBSERVER_PROTOCOL.md) specifies the planned human evaluation. Each observer sees two versions of an expression per trial. After the first label, the fixed strategy uses a predefined alternate and the targeted strategy can select an alternate for the named misreading. Both strategies hold the intended emotion and camera view constant and offer a second viewing opportunity. Initial recognition is a label-matching measure. Repair recovery is evaluated only after a named first misreading followed by an observed second label. The planned primary comparison averages each eligible observer’s targeted-minus-fixed recovery difference. Technical failures, unclear initial labels and withdrawals have separate handling. Calibration observers and main-study observers would be distinct groups.

### 4.7 Ethics and data handling

No recruited-participant data enter the analysis. The browser rehearsal and operator-run dialogue comparisons were conducted as acceptance tests. No ethics approval is claimed for a participant study. Before any human study, the researcher must obtain institutional approval, finalize consent and withdrawal procedures, identify risks and inclusion criteria, set a retention/deletion policy, determine access controls, and freeze the study protocol. Any user-facing model or camera statement must avoid implying reliable emotion diagnosis.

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

At case level, 24 expressions matched in both runs, six moved from incorrect to correct, and ten remained incorrect. In the baseline, all 16 mismatches selected Neutral. After revision, 6 of the 10 residual mismatches selected Neutral, 3 selected Excitement, and 1 selected Concern. Three Joy cases remained incorrect while their selected expressions became more varied. The policy revision improved delivery on the authored profile while changing the types of residual errors.

| Policy event | Expected positives | Observed expected positives, baseline / revised | Unexpected positives, baseline / revised |
| --- | ---: | ---: | ---: |
| Clarification | 4 | 4 / 4 | 2 / 3 |
| Explicit repair | 2 | 1 / 1 | 0 / 0 |

The extra clarification in the revised run explains the one-case decrease in overall clarification agreement. The high repair agreement of 39 out of 40 also reflects 38 correctly absent repair events. Only one of the two expected positive repairs occurred in each run. These denominators matter when interpreting performance on rare events. The timing values describe separate executions of the software. A causal estimate of latency cost would require repeated measurements and controls for run-order and machine-load variation.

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
| Any first non-match followed by a correct second label | 0/2 | 0/2 | 0/4 |
| Correct first label followed by an incorrect second label | 1/6 | 0/6 | 1/12 |

Eleven pairs matched the intended emotion at both stages. The same three-quarter-view Concern pair was labelled Surprise at both stages in both completed runs. The early front-view Joy clip was labelled Unclear twice in the first completed run and Surprise once in the second. These recurring confusions identify stimuli to inspect before freezing a study pack. Of the 16 second clips, 12 were matched fillers, two followed the fixed-alternate rule after a named error, and two used fallbacks. The four first non-matches included one Unclear label. Under the planned protocol’s narrower eligibility rule, three trials had a named first misreading and an observed second label. None recovered. The two fixed trials occurred in one run and the targeted fallback occurred in the other, so neither run contributed an eligible pair of strategies. No confusion-specific alternate was delivered in the exported rehearsal. These data describe workflow and stimulus observations from repeated clips. The planned comparison requires a calibrated pack and eligible paired observations.

### 5.6 Operator-run A/B/C dialogue comparisons

The operator manually tested Exam repair, Mixed news and Emotion coverage in all three conditions. The study-mode comparisons cover nine distinct sessions and 45 turns. The Exam repair export matched the previously recorded sessions and was counted once. A used scripted replies. Each B and C session reported local inference with `qwen3-0.6b-q4_k_m`. Participant codes and assigned condition orders were blank.

Playback counts are given over recorded turns.

| Scenario | A playback | B playback | C playback | C clarifications | C repairs |
| -------------------- | --------: | --------: | --------: | -----------: | -------: |
| Exam repair | 2/3 | 3/3 | 3/3 | 0 | 1 |
| Mixed news | 2/2 | 2/2 | 2/2 | 1 | 1 |
| Emotion coverage | 10/10 | 10/10 | 10/10 | 1 | 1 |
| Total | 14/15 | 15/15 | 15/15 | 2 | 3 |

A and B logged zero clarifications and repairs. C logged one conversational repair per scenario and one clarification in each of Mixed news and Emotion coverage. These two scenarios include potentially conflicting affect cues and all three include an explicit correction.

Backend time includes inference and ends before playback. The end-to-end mean measures turn arrival to the first recorded playback completion, using one sample per timed turn. Each mean is in milliseconds. One A turn in Exam repair lacked a completion and timing sample. The export gives no reason for the missing event.

| Scenario | Condition | Backend (ms) | Inference (ms) | End-to-end (ms) | Samples |
| -------------------- | :----------: | ----------: | ----------: | ------------: | ---------: |
| Exam repair | A | 0.98 | — | 2,066.12 | 2 |
| Exam repair | B | 4,570.22 | 4,569.30 | 6,193.35 | 3 |
| Exam repair | C | 4,390.69 | 4,389.55 | 7,923.13 | 3 |
| Mixed news | A | 0.95 | — | 1,462.10 | 2 |
| Mixed news | B | 4,663.32 | 4,662.37 | 5,952.69 | 2 |
| Mixed news | C | 4,335.14 | 4,333.71 | 6,215.35 | 2 |
| Emotion coverage | A | 0.95 | — | 1,090.12 | 10 |
| Emotion coverage | B | 6,784.11 | 6,782.85 | 8,098.46 | 10 |
| Emotion coverage | C | 6,404.83 | 6,403.51 | 9,180.29 | 10 |

Qualifying audio or motion events can contribute to playback counts. These comparison exports contain no event-level modes, per-turn gesture labels, device information or deployed revision. They leave expression accuracy, microphone input, audible speech, speech–motion synchrony and physical NAO performance unverified.

The operator also supplied a distinct deterministic demo export for Exam repair. It recorded nine turns, one C repair, zero clarifications and zero recorded playback completions, with no model invocations. The backend means were 0.65 ms in A, 0.56 ms in B and 0.68 ms in C. The demo turns are excluded from the study-mode totals and timings.

### 5.7 Participant-study status

This manuscript reports browser rehearsal responses and operator-run dialogue tests. No formal participant sessions or participant ratings were collected. A participant-level estimate of recognition, a strategy effect on repair recovery, and survey outcomes such as perceived appropriateness and trust are therefore unmeasured. The draft protocol specifies how the recovery comparison would be reported once independent calibration, approval and data collection are complete.

## 6. Discussion

### 6.1 RQ1: multimodal integration and privacy

The prototype demonstrates a concrete integration path for text, transcribed voice and an optional local visual cue. It uses explicit opt-in for visual analysis, disposes of camera streams when controls close, and keeps raw frames in the browser. The server stores derived cue/score fields rather than images. Voice has a different boundary: recordings are transmitted to the transcription server, so cloud hosting moves audio off-device even though the application does not persist it. The implementation therefore supports a limited data-minimization claim, not a blanket claim that all modalities remain local.

The face classifier computes simple averages over selected blendshapes and uses fixed thresholds. Its scores are heuristic outputs and are not calibrated probabilities. The feature's tests establish that the code maps selected synthetic blendshape values to labels as designed; they do not establish psychological validity, robustness to lighting or camera position, demographic fairness, or user acceptance.

### 6.2 RQ2: affect, clarification and repair conformance

The paired increase from 24 to 30 correctly delivered expressions was concentrated in indirect anticipation and surprise cases, which were the intended targets of the revision. The decline in clarification agreement came from one additional clarification on a case without an authored clarification flag. Both runs detected all four expected clarification cases. The revision reduced the count of missed expressions and increased the count of unexpected clarification events on the same profile. A repeated comparison would be needed to decide whether that behaviour persists, and a human evaluation would be needed to decide whether the extra question is useful or disruptive. Similarly, 39/40 repair agreement should be read alongside 1/2 observed expected repairs. The comparison holds the deployed model constant. A matched rules-only comparison would be required to estimate the model’s independent contribution.

The 20-turn rehearsal shows that B and C software paths can preserve condition ordering and exercise repair logic. Because its dialogue is deterministic and prompts are fixed, it provides no evidence that adaptive interaction improves perceived appropriateness or trust.

### 6.3 RQ3: simulated motion and timing

All 40 selected clips completed in each recorded benchmark run. Expression delivery remained imperfect even when controller completion was universal. Browser observation, server queueing, and simulator time are linked but distinct. In the operator comparisons, C had a lower mean backend response time and a longer mean end-to-end time than B in all three scenarios. The summaries describe one run per scenario and condition and omit event-level timing. Repeated runs with matched playback modes and turn-level traces would be needed to attribute this timing difference. Acoustic onset, perceived synchrony, and physical-robot latency require their own measurements.

### 6.4 What the observer rehearsal establishes

The Azure rehearsal verified that playback and response export could complete across both stages. The repeated Concern and Joy confusions give the calibration team concrete stimuli to inspect, but the development sample has no eligible paired comparison and includes no deliveries selected by a calibrated confusion mapping. Pooling first- and second-stage recognition percentages across all 16 trials would mix correct first answers, unclear labels, and named errors. The purpose of a targeted strategy is to improve outcomes for the last group, which is why the proposed study treats recovery following a named misreading as a separate outcome.

A future positive paired difference would support the use of first-label information for the frozen stimulus pack. Its practical value would also depend on how often a named error occurs, how often the mapping has support, and whether the same pattern appears across clips and views. Reporting those denominators alongside recovery would show how often the strategy has an opportunity to help.

### 6.5 Overall contribution

The main contribution is an integrated and testable simulation workflow with explicit uncertainty and modality boundaries. It supports future controlled studies by freezing scenarios, logging condition and controller events, and separating mock, simulated and physical execution. Its central result is that 40 of 40 motions can complete while the intended expression is delivered in only 24 or 30 cases, depending on the policy. Future evaluation should therefore keep interpretation quality, motion delivery and subjective human response as separate outcomes.

## 7. Limitations and threats to validity

### 7.1 Construct validity

The benchmark scores agreement with authored labels. A match can confirm that implementation follows an intended design for a scenario. It does not settle whether the user’s emotional state was inferred correctly or whether the robot’s expression felt appropriate. Clarification and repair flags record implemented events rather than perceived understanding. The visual cue is a blendshape heuristic, and voice RMS is acoustic level. Neither was validated as an affect classifier. Browser speech events, controller wall-clock measurements and simulated motion time describe different processes.

### 7.2 Internal validity and analysis scope

The paired policy comparison used the same prompts, model identifier, browser, motion profile and target labels. The runs were sequential and each revision was observed once, leaving run-to-run variation and machine-load variation unmeasured. The revised package included both rule and prompt changes. Its observed differences cannot be attributed to an individual rule, model prompt or novel model capability. The observer rehearsal used repeated clips and yielded no observer with qualifying recovery trials in both strategies. It is useful for detecting workflow issues and potential stimulus confusions.

### 7.3 External validity and deployment

The benchmark uses 40 synthetic English scenarios and a balanced five-expression scope. Natural conversations can differ in language, ambiguity and prevalence of the tested labels. Simulated NAO motion and a browser viewport constrain the gestures, camera viewpoints and timing that users receive. Physical transfer requires a separate study, including robot-specific validation and an independently tested stop mechanism. Microphone and speaker performance, browser permissions, accessibility, and face-model downloads also depend on the target device and deployment.

### 7.4 Human-subject evidence and governance

The thesis has no approved participant outcome dataset. Appropriateness, naturalness, trust, and perceived synchrony cannot be inferred from controller logs or the two development rehearsals. Participant use requires a reviewed protocol, consent and withdrawal procedures, a frozen stimulus pack, device acceptance and tested data handling on a private deployment. Technical tests verify defined paths under the conditions recorded in the test evidence.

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
22. Amirova, A., et al. (2021). 10 years of human–NAO interaction research: A scoping review. *Frontiers in Robotics and AI, 8*, 744526. https://doi.org/10.3389/frobt.2021.744526
23. Esterwood, C., et al. (2025). Virtually the same or realistically different? A meta-analysis of real vs. “not so real” robots. *Proceedings of the 2025 ACM/IEEE International Conference on Human-Robot Interaction*, 559–568. https://doi.org/10.1109/HRI61500.2025.10974086
24. Li, R., et al. (2019). Comparing human-robot proxemics between virtual reality and the real world. *Proceedings of the 14th ACM/IEEE International Conference on Human-Robot Interaction*, 431–439. https://doi.org/10.1109/HRI.2019.8673116
25. Chang, S., Anderson, A., & Hofman, J. M. (2025). ChatBench: From static benchmarks to human-AI evaluation. *Proceedings of the 63rd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, 26009–26038. https://doi.org/10.18653/v1/2025.acl-long.1262
26. Demszky, D., Movshovitz-Attias, D., Ko, J., Cowen, A., Nemade, G., & Ravi, S. (2020). GoEmotions: A dataset of fine-grained emotions. *Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics*, 4040–4054. https://doi.org/10.18653/v1/2020.acl-main.372
27. Poria, S., Hazarika, D., Majumder, N., Naik, G., Cambria, E., & Mihalcea, R. (2019). MELD: A multimodal multi-party dataset for emotion recognition in conversations. *Proceedings of the 57th Annual Meeting of the Association for Computational Linguistics*, 527–536. https://doi.org/10.18653/v1/P19-1050
28. Deas, N., Perez Mejia, I. E., Yang, E., & McKeown, K. (2026). Characterizing and evaluating working emotion vocabularies in multilingual large language models. *Proceedings of the 64th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, 47272–47294. https://doi.org/10.18653/v1/2026.acl-long.2188
29. Zitkovich, B., Yu, T., Xu, S., et al. (2023). RT-2: Vision-language-action models transfer web knowledge to robotic control. *Proceedings of the 7th Conference on Robot Learning*, PMLR 229, 2165–2183. https://proceedings.mlr.press/v229/zitkovich23a.html
30. Kim, M. J., Pertsch, K., Karamcheti, S., et al. (2025). OpenVLA: An open-source vision-language-action model. *Proceedings of the 8th Conference on Robot Learning*, PMLR 270, 2679–2713. https://proceedings.mlr.press/v270/kim25c.html
31. Billing, E., Rosén, J., & Lamb, M. (2023). Language models for human-robot interaction. *Companion of the 2023 ACM/IEEE International Conference on Human-Robot Interaction*, 905–906. https://doi.org/10.1145/3568294.3580040
32. Zhao, H., Li, L., Chen, S., et al. (2024). ESC-Eval: Evaluating emotion support conversations in large language models. *Proceedings of the 2024 Conference on Empirical Methods in Natural Language Processing*, 15785–15810. https://doi.org/10.18653/v1/2024.emnlp-main.883
33. Rahmani, H. A., Wang, X., Feng, Y., Zhang, Q., Yilmaz, E., & Lipani, A. (2023). A survey on asking clarification questions datasets in conversational systems. *Proceedings of the 61st Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, 2698–2716. https://doi.org/10.18653/v1/2023.acl-long.152
34. Zhang, T., Qin, P., Deng, Y., Huang, C., Lei, W., Liu, J., Jin, D., Liang, H., & Chua, T.-S. (2024). CLAMBER: A benchmark of identifying and clarifying ambiguous information needs in large language models. *Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, 10746–10766. https://doi.org/10.18653/v1/2024.acl-long.578
35. Suri, M., Mathur, P., Lipka, N., Dernoncourt, F., Rossi, R. A., & Manocha, D. (2026). Structured uncertainty guided clarification for LLM agents. *Findings of the Association for Computational Linguistics: ACL 2026*, 40811–40838. https://doi.org/10.18653/v1/2026.findings-acl.2028
36. Peng, Y., Ma, Z., Liu, C., Chao, Y.-W., Chen, X., & Chng, E. S. (2026). Proactive for uncertainty: Cause-aware error diagnosis and interactive clarification for spoken dialogue systems. *Findings of the Association for Computational Linguistics: EMNLP 2026*, 50131–50152. https://doi.org/10.18653/2026.findings-emnlp.2332
37. Häring, M., Bee, N., & André, E. (2011). Creation and evaluation of emotion expression with body movement, sound and eye color for humanoid robots. *2011 IEEE RO-MAN*, 204–209. https://doi.org/10.1109/ROMAN.2011.6005263
38. Cohen, I., Looije, R., & Neerincx, M. A. (2011). Child’s recognition of emotions in robot’s face and body. *Proceedings of the 6th International Conference on Human-Robot Interaction*, 123–124. https://doi.org/10.1145/1957656.1957692
39. English, B. A., Coates, A., & Howard, A. (2017). Recognition of gestural behaviors expressed by humanoid robotic platforms for teaching affect recognition to children with autism: A healthy subjects pilot study. *Social Robotics*, 567–576. https://doi.org/10.1007/978-3-319-70022-9_56
40. Consoli, I., Mattutino, C., & Gena, C. (2024). Children’s interpretation of emotional body language displayed by a humanoid robot: A case study. *Adjunct Proceedings of the 32nd ACM Conference on User Modeling, Adaptation and Personalization*, 207–210. https://doi.org/10.1145/3631700.3664888
41. Bender, E. M., & Friedman, B. (2018). Data statements for natural language processing: Toward mitigating system bias and enabling better science. *Transactions of the Association for Computational Linguistics, 6*, 587–604. https://doi.org/10.1162/tacl_a_00041
42. Buolamwini, J., & Gebru, T. (2018). Gender shades: Intersectional accuracy disparities in commercial gender classification. *Proceedings of the 1st Conference on Fairness, Accountability and Transparency*, PMLR 81, 77–91. https://proceedings.mlr.press/v81/buolamwini18a.html
43. Mitchell, M., Wu, S., Zaldivar, A., et al. (2019). Model cards for model reporting. *Proceedings of the Conference on Fairness, Accountability, and Transparency*, 220–229. https://doi.org/10.1145/3287560.3287596
44. Gros, D., Li, Y., & Yu, Z. (2021). The R-U-A-Robot dataset: Helping avoid chatbot deception by detecting user questions about human or non-human identity. *Proceedings of the 59th Annual Meeting of the Association for Computational Linguistics and the 11th International Joint Conference on Natural Language Processing (Volume 1: Long Papers)*, 6999–7013. https://doi.org/10.18653/v1/2021.acl-long.544
45. Qiu, J., He, Y., Juan, X., et al. (2025). EmoAgent: Assessing and safeguarding human-AI interaction for mental health safety. *Proceedings of the 2025 Conference on Empirical Methods in Natural Language Processing*, 11741–11756. https://doi.org/10.18653/v1/2025.emnlp-main.594
46. Judd, C. M., Westfall, J., & Kenny, D. A. (2012). Treating stimuli as a random factor in social psychology: A new and comprehensive solution to a pervasive but largely ignored problem. *Journal of Personality and Social Psychology, 103*(1), 54–69. https://doi.org/10.1037/a0028347

## Appendix A. Reproducibility artifacts

- [Condition C benchmark profile](emotion_benchmark_v1.json) and [B/C deterministic rehearsal profile](pilot_profile.json).
- Reference benchmark in [CSV](results/nao-expression-benchmark-v1.csv) and [JSON](results/nao-expression-benchmark-v1.json).
- Paired rerun artifacts for the [baseline policy](results/nao-expression-paired-baseline.json) and [revised policy](results/nao-expression-paired-revised.json), with the change description in [pull request 15](https://github.com/hussnaingujjar733/emora-nao/pull/15).
- [Benchmark procedure](EMOTION_BENCHMARK.md), [B/C pilot report](PILOT_RESULTS.md), and [pilot runbook](PILOT_RUNBOOK.md).
- Proposed [live interaction protocol](PROTOCOL.md), [silent gesture observer protocol](GESTURE_OBSERVER_PROTOCOL.md), and [operator workflow](GESTURE_REPAIR_STUDY.md).
- Browser acceptance evidence: two development CSV exports, deduplicated by run and trial, for profile `gesture-repair-rehearsal-v1`. Section 5.5 reports aggregates. The raw exports were retained separately.
- Operator-run dialogue evidence covers `exam-repair-v1`, `mixed-news-v1` and `emotion-coverage-v1` in study mode, plus an Exam repair demo. Section 5.6 reports session-deduplicated aggregates. The raw exports were retained separately.

The [BibTeX bibliography](references.bib) is available for citation managers. The [literature reference audit](REFERENCES.md) records the source used to check bibliographic metadata and distinguishes proceedings catalogue checks, author-maintained records, and works consulted through an accessible thesis.

The original and paired benchmark reports record the same SHA-256 fingerprint for the frozen stimulus profile. The JSON artifacts also preserve timestamps, model and browser identifiers, condition, per-case outcomes, and timing samples. The links above are relative to the repository's `thesis/` directory.

## Appendix B. Future participant study

The silent gesture study first requires independent calibration to identify plausible misreadings and a fair fixed alternate for each retained starting clip. The main comparison would then use the frozen media, match target and view within each pair, balance strategy assignment and record first and second labels without correctness feedback. The full protocol defines eligibility, the study-session script, missingness and the paired outcome.

The primary report would state the numbers of observers enrolled, started, completed, withdrawn and eligible for paired analysis. The tables would give initial recognition by view, eligible errors and recoveries in each assigned strategy, the observer-paired difference and uncertainty, confusion counts, and technical failures. Actual targeted selections and fixed fallbacks would be reported alongside the assigned-strategy result. A participant needs an eligible case in both strategies to contribute to the paired estimate. The study could complete with too few such observers for a precise estimate, so sample planning must use eligibility as well as recruitment counts.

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
