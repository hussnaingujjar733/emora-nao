# EMORA-NAO silent gesture observer protocol

**Protocol v0.1 for supervisor and institutional review.** Current evidence consists of two completed development rehearsals with 16 paired trials and 32 saved labels, plus a separate run with a first-clip playback failure. Calibration, human-subject approval, recruitment and formal data collection are pending. The [operator guide](GESTURE_REPAIR_STUDY.md) describes the Studio workflow. The [live dialogue protocol](PROTOCOL.md) covers a separate B/C comparison.

## Question and design

Does a second NAO clip selected to address a viewer’s specific first misreading improve recovery over a predefined second clip? Recovery means the viewer’s second emotion label matches the intended emotion after a named first misreading.

Use a within-observer comparison of **fixed alternate** and **confusion-specific alternate**. Keep the intended emotion and camera view constant within a trial. Both strategies show two silent clips and use the same response options, so both give observers a second chance. The proposed pack contains eight trials, two initial clips per combination of Joy or Concern and front or three-quarter view. Each observer receives one initial clip per strategy in each combination. The Studio alternates assignment for each initial clip across successive runs and shuffles order using its saved seed. Create one run per observer at session start. Log interrupted or unused allocations so that actual arm balance can be checked.

The system reuses the fixed alternate when the first label is correct, is **Unclear**, or is an unmapped misreading under the targeted strategy. Keep those actions in the audit. Participants see the clips and labels without target, strategy, or correctness feedback. The researcher uses a separate operator view.

## Calibration and pack approval

1. **Review candidate stimuli offline.** Use the repeated Concern → Surprise and front-view Joy confusion in the development rehearsal to choose clips for review. Check recording quality, silence, duration, framing and format under both views. Keep clip identities and authored target labels stable.
2. **After approval for human calibration**, use a separate group of observers. For each initial clip, record first-label confusions. To estimate recovery for a named misreading, allocate eligible viewers across candidate second clips. Keep wording, response choices and viewing conditions constant. Record the eligible observations and recoveries for every candidate. A single-clip recognisability rating alone cannot estimate conditional recovery.
3. Choose the fixed alternate using performance across named initial errors. Choose confusion-specific alternates using performance for particular wrong labels. Agree on minimum calibration support, ranking and tie-breaking rules before viewing the calibration data. Where no distinct alternate has sufficient support, replace or drop the initial clip and preserve balance within emotion and view. A retained clip needs at least one supported distinct targeted alternate to satisfy the manifest schema. Retain the fixed alternate for unsupported wrong labels.
4. Save the calibration selection rationale and freeze the separate study manifest, clip checksums, response choices and application revision. Keep calibration observers out of the main sample. Use the same frozen WebM media and tested browser configuration for all observers.

## Recruitment and visit

**Proposed sample:** up to 25 adult observers for a feasibility study, subject to approval. Access to 25 volunteers is a recruitment opportunity. Precision also depends on how many observers have an eligible first misreading with a second response in **both** strategies. Use the approved calibration rates to estimate paired yield and precision before choosing the final target and stopping rule. Agree with the supervisor whether the thesis needs a feasibility estimate or a powered confirmatory comparison.

Recruit adults who can understand the approved English instructions and response labels and view the stimuli using the approved setup and any permitted accommodations. Confirm eligibility and approved consent before assigning an operator code. Record only the approved screening information. Keep consent records and any contact details separately from trial exports.

**Script for the participant view, to review with the consent materials**

> You will see two short silent robot clips in each trial. After each clip, choose the label that best describes the movement as you understood it. Choose **Unclear** if you cannot interpret the movement. If a clip cannot be watched, use **Report playback problem**. The researcher will not tell you which label to choose. You can stop at any time.

Use an operator-guided practice run outside the participant dataset. Measure the actual session duration in a researcher dry run before advertising a time estimate. Run the study on the approved private setup. Use the same study link if an observer needs to resume. Debrief after completion using the approved wording about the two ways the second clip was selected. If an observer withdraws, follow the approved procedure for linking the operator code to the run and excluding or deleting their data. Confirm the withdrawal procedure works before recruitment.

## Prespecified analysis for supervisor review

| Outcome | Denominator and handling |
| --- | --- |
| Initial recognition | All recorded first labels. A submitted **Unclear** stays in this denominator as an unmatched answer. Report the **Unclear** count separately. A first-clip failure or a missing first response has no initial perception score. |
| Primary repair recovery | Trials with a named incorrect first label and an observed second label. A second **Unclear** counts as no recovery. First responses that were correct or **Unclear** are ineligible. A second-clip playback failure or missing answer is missing recovery evidence. |
| Paired effect | For each observer with an eligible trial in both strategies, compute targeted recovery rate minus fixed recovery rate. Average these observer-level differences and report percentage points, paired sample size, eligible trial counts by arm, and uncertainty. |
| Technical failures and fallback | Report missing and failed responses separately by stage and strategy, incomplete runs, and counts of actual confusion-specific deliveries and fixed fallbacks. Keep named wrong responses with unmapped fallbacks in the assigned targeted strategy when the second answer exists. |

Use the exported CSV and JSON from the frozen study version. Link one run to each consenting observer using the approved operator list. Apply any required exclusions using that list before using the export for the thesis. A partly completed run can contribute usable observations under the same rules unless it must be removed under the approved procedure. The Studio pairs by run identifier and cannot on its own enforce observer uniqueness or an external withdrawal list. Report numbers enrolled, started, completed, withdrawn and included in paired analysis. Report confusion counts by emotion and view and label any view comparisons exploratory. The Studio’s seeded bootstrap interval is descriptive and becomes particularly unstable with few paired observers. If no qualifying pair exists, report that the paired effect could not be estimated.

## Release checklist

- [ ] Supervisor agrees on the silent-gesture question, sample rationale, calibration rule and analysis plan.
- [ ] Institutional approval covers calibration, consent, debriefing, withdrawal, access, retention and deletion.
- [ ] Researcher-only dry run verifies both arms, playback, resume, technical-failure logging and CSV/JSON; candidate clips also play as frozen WebM on the intended device.
- [ ] Calibration is complete under approval and the private study manifest, checksums and operator procedures are frozen.
- [ ] Private deployment is tested with its approved HTTPS or supervised local access policy. Keep operator keys and private run links out of Git, the thesis and public messages.

For named calibration mappings, the Studio uses prerecorded clips and a lookup in the manifest. The observer comparison tests the selection strategy. An LLM effect, live conversational appropriateness, and physical NAO performance require separate studies.
