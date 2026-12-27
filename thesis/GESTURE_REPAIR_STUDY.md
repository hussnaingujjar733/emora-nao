# Gesture repair evaluation

The [silent gesture observer protocol](GESTURE_OBSERVER_PROTOCOL.md) defines the approval, calibration, recruitment, and analysis steps for formal data collection. This guide describes the technical workflow.

Open **Emotion Evaluation** from the Research Studio navigation. Select **Start rehearsal** and **Open participant view**. Each run has eight trials. A trial shows two silent NAO clips and asks for a guess after each clip. The browser enables choices when video playback finishes. Refreshing or reopening the run link resumes saved progress. Use **Report playback problem** if a clip cannot be watched.

In the researcher tab, select **Refresh results** or export CSV or JSON. Rehearsal responses are workflow data. The example mappings use illustrative choices and have no participant-derived calibration.

If a rehearsal browser cannot play WebM, choose **Play MP4 version**. The Studio uses the H.264 rendition of the same selected clip for the remainder of that rehearsal page session. Those renditions reuse the source frame sequence and timing. Approved study runs use the WebM files identified by the frozen manifest.

## Stimulus design

The bundled pack uses native Webots R2025a recordings of approved expressive-v2 `JOY_01` and `CONCERN_01` gestures. Each gesture was captured from the front and from three-quarter view. Four equal-length silent video variants per angle change the timing of the same captured movement. Timing edits operate on video frames. The controller receives existing gesture IDs. Source, view and byte hashes are in `backend/study_assets/manifest.json`.

A run includes one fixed and one targeted trial within each emotion and view pair. The assignments reverse across successive runs, and the trial order is shuffled using a saved seed. The fixed strategy uses the same alternate for all guesses for a given initial stimulus. The targeted strategy can select another alternate when the observer reports a supported specific misreading. Correct responses, unclear responses and cases without a calibrated mapping receive an alternate through the fixed path. All participant trials have the same appearance and the same two-stage flow. Trial responses never show correctness.

The two headline metrics are initial recognition and repair recovery. Repair recovery uses named first misreadings with a second response. Playback failures and unclear first guesses are visible separately. The participant-paired difference averages each available run's targeted-minus-fixed recovery rate. Runs need a named first misreading in both strategies to contribute. The optional interval is a descriptive seeded participant bootstrap. The data export retains per-trial rows for independent analysis.

## Create another frozen pack

To reproduce the example captures, start the expressive Webots Studio on localhost with the live camera. Run this from the source checkout with FFmpeg on PATH.

```sh
python simulation/capture_gesture_study.py --url http://127.0.0.1:7860 --output /path/to/new-pack
```

Record in an isolated studio while the capture runs. The script restores the original camera afterwards. Review the rendered clips and keep the original version with any results that refer to it.

For an approved participant study, prepare a separate manifest with `purpose: "study"` and a new version. Use the bundled manifest as a schema example. Provide UUID-named WebM files beside it, their SHA-256 checksums, a fixed alternate and alternate mappings derived from an independent calibration. Use an even number of distinct first clips for each emotion and view. Choose the fixed alternate using the pretest, and keep the timing, presentation and eligibility rules fixed before participant evaluation.

## Participant roster

Use the roster in a private Studio served through localhost or approved HTTPS. Enable it by setting `EMORA_EVALUATION_STUDY_KEY` to a private random secret of at least 24 characters and restarting the server. With only this setting, the bundled eight-trial pack supports operator rehearsals. Use synthetic responses. For example, on a private native installation:

```bash
export EMORA_EVALUATION_STUDY_KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_urlsafe(32))')"
EMORA_ENABLE_PAID_API=0 .venv/bin/python -m uvicorn backend.main:create_app --factory --port 8765
```

Retrieve the operator key privately in your terminal when opening the researcher view. Keep it in the server configuration across restarts. On Docker Desktop, pass the environment variables through `compose.desktop.yml`. For an approved study, set `EMORA_EVALUATION_STUDY_MANIFEST` to the path of the calibrated eight-trial manifest as seen from the running container. Mount its media directory read-only using a private Compose override. Keep the SQLite session volume across restarts.

1. In **Emotion Evaluation**, choose **Rehearsal** for a dry run or **Approved study** when the calibrated pack and institutional approval are in place. Enter the operator key and click **Refresh roster**.
2. Select the assigned code from `P01` through `P10`. Record approved consent through the institutional process and confirm it in the Studio before creating a study invitation. Keep the names and consent records in the approved storage outside the Studio. The roster stores participant codes and progress.
3. Give each participant their private link. In the participant view, the assigned code is preselected and they can read the task card before choosing **Start or resume task**. On the approved study deployment, the generic participant page is `/?evaluate=participant` if they have the code and invitation separately. The same invitation resumes progress, including on another browser. A completed invitation returns the completion screen. **Replace invitation** closes access through the earlier invitation while retaining progress.
4. Monitor **Trials recorded**. A recorded playback failure advances the trial and is exported as a failure. For a withdrawal, use **Withdraw participant** and follow the approved retention or deletion procedure. This closes task access and excludes the run from roster research exports. The action retains the stored record for handling under that procedure.
5. Under **Research results**, choose **Participant roster** and export CSV or JSON. The export adds `participant_code` to the existing trial, assignment, answer, media and failure records. **Direct runs** contains the legacy operator-created runs. Rehearsal and study exports use separate modes. Archive the exact media, manifest and SQLite database. The original pack is required to resume or export its runs.

## Secondary speech timing preview

The researcher screen contains two versions of the same recorded Joy movement. Both use the same local synthetic utterance. Speech begins at offsets of 450 ms and 1,050 ms from the first video frame. These clips illustrate the timing factor outside the silent experiment. They do not contribute to its dataset. Compare them on a device with working audio before designing an approved timing study.

To create another pair with FFmpeg and ffprobe, use a frozen silent WebM and a consented or synthetic speech file.

```sh
python simulation/make_timing_pair.py --video input.webm --speech speech.wav \
  --first-ms 450 --second-ms 1050 --output /path/to/new-timing-pair
```

The muxer copies the video stream and records the source hashes and offsets. Keep camera, video and speech identical when evaluating timing. Treat perceived synchronisation and appropriateness as separate outcomes from silent emotion recognition.
