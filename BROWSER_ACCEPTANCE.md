# Real-browser voice acceptance

Use the owner-only HTTPS preview, or localhost if the studio runs on your computer. Use your own device's browser for microphone and audible playback checks. Record the browser version, OS, microphone and selected voice. Use synthetic example phrases and leave participant data out of this check.

1. Choose **Record voice**, deny the prompt, and confirm the permission error appears. Type a message and verify it sends.
2. Allow microphone access in browser settings. Record “I passed my exam,” stop, review the editable transcript, then send it. Confirm the microphone indicator turns off and the studio displays `JOY_01`.
3. Select **Read reply**. Listen for audible playback and confirm the humanoid starts moving near speech onset. Check that the timeline shows Speech started, Gesture started, and both completion events. If no voice is installed, check the text reply and error state.
4. Replay and choose **Stop audio** while motion is active. Confirm sound stops, the humanoid settles into neutral, and the timeline shows interruption. Replay again and confirm recovery.
5. Start another recording and cancel it. Verify the browser releases the microphone and the input keeps its previous text. Download **CSV** or open **JSON** and confirm the logged playback outcomes and timings.
6. Choose **Start hands-free**, say “I passed my exam,” and pause. Confirm the turn sends automatically and the microphone indicator turns off while you hear the reply. In the live Webots view, check whether `JOY_01` starts around speech onset. Wait for **Listening**, say a second phrase and verify it becomes a new turn in the same conversation.
7. Interrupt an audible reply with **Stop audio** and check that listening resumes. Then choose **Stop hands-free** and verify capture stays off. Restart hands-free, switch to another tab and check that hands-free ends.

Repeat on available Chrome, Firefox and Safari devices. The browser reports lifecycle timings, which can differ from sound heard through speakers or headphones. Automated Cloud tests use prerecorded virtual microphone input and instrumented speech callbacks. They do not establish device permission prompt behavior, audible playback, perceived synchronization, cross-browser recording, or physical NAO motion.

## Comparison export acceptance

1. Start a test instance with `EMORA_ALLOW_DEMO=1`. Open **Experiment Studio** and use **Run all conditions** for a text-only demo. Download the comparison CSV and confirm `mode=demo`, the scenario ID and version, blank participant fields, and zero playback for the reference sessions.
2. With the live Webots viewport active, start each condition individually for the same scenario. Submit the prompts in order and wait for each linked Webots motion to complete. Select **Compare A / B / C** after the jobs complete. In the export, compare `playback_runs` with the number of turns that delivered a motion or speech.
3. Replay a completed turn and re-export. Its raw session log should include the replay, while the comparison count stays fixed. Check `mean_backend_response_ms` and `mean_end_to_end_ms` separately. The latter includes any wait before starting playback.
4. On a recorded-and-submitted voice turn, check `voice_transcribed=true` in the session export. On a typed turn it is false. Use the [study API checks](thesis/PILOT_RUNBOOK.md#local-qwen-study-smoke-test) to verify model invocation independently of the demo.

## Windows desktop launcher

1. Start Docker Desktop in Linux container mode. Double-click **Start EMORA Studio.cmd** and wait for the Studio browser window and **Live Webots camera**. The default profile starts local Qwen. An opted-in demo displays **DEMO MODE — NOT FOR PARTICIPANT DATA**.
2. Open **Microphone and camera**. Grant the relevant permissions when starting a recording or preview. With a USB microphone plugged in, choose it and record a phrase while speaking into that device. Stop, confirm the expected transcript and repeat with **Default microphone**.
3. Select a laptop or USB camera and choose **Show my camera**. Switch sources and verify the image changes. Close **Microphone and camera** and confirm the camera activity indicator turns off. Reopen the controls and start a fresh preview.
4. With the camera preview active, enable **Use local expression cues**. On first use, allow the pinned runtime and face model to download. Confirm a possible cue appears only when the model sees a strong expression, then send a neutral text turn and verify the robot asks a cautious clarification without an expressive gesture. Send a direct self-report such as “I feel sad” and verify the text remains authoritative. Turn analysis off and close the controls; confirm the camera indicator stops.
5. With browser network tools, confirm camera frames are not uploaded; interaction requests may contain only the derived cue and score. Inspect the session export for cue/voice-energy summaries and verify it contains no image, video or raw audio. Block the model hosts and confirm preview, text and voice transcription still work.
6. Send a test message and save its session JSON URL. Run `& '.\Start EMORA Studio.cmd' -Stop` in PowerShell, reopen the launcher and confirm that the saved URL still returns the session. Use the same port for both launches.

## Motion Studio on Windows

1. Open **Motion Studio** beside the live Webots camera. Verify that measured and commanded angles appear for **HeadYaw**, then add a second pose, mirror it, save the clip and load it again. Choose **Preview in Webots** and check that NAO performs both poses and returns to rest.
2. Open **Voice commands**, record “raise your right hand,” stop to transcribe, correct the text if needed, and choose **Move NAO**. Repeat with a head turn and a knee bend and confirm the requested side. Try “don't turn your head left” and confirm that no clip runs.
3. Start another motion and choose **Stop motion** after it begins. Watch NAO return to rest and confirm the controller reports the stop. Execute a new command to check recovery.
4. Open **Microphone and camera** and choose **Show my camera**. Test the browser permission prompt and turn the camera off. Return to **Live interaction**, enable **Review spoken turns**, start hands-free and confirm that an edited transcript is the one sent to the dialogue.

### Arm and hand animation

In **Pose timeline**, choose **Left arm** and adjust **Elbow bend**, **Wrist turn** and **Hand grip**. Add a second pose and mirror it to the right arm. Save and reload the clip, then preview it. Confirm the selected side moves in each keyframe, the fingers curl and release, and NAO returns to rest after the final pose.

### Linked legs and saved voice replay

1. Choose **Pose timeline → Legs** and increase **Knee bend**. Verify that both ankles and hips adjust with it. Adjust one linked slider and confirm the other compensates.
2. Add an arm pose, save the clip as **Greeting** and reload the page. In **Voice commands**, record “play my greeting” and choose **Transcribe command**. If necessary, correct the transcript and select **Review clip**.
3. Confirm that NAO remains at rest until **Confirm playback** is selected. Then watch the saved sequence, check for support under both feet and choose **Stop motion** during a second replay. Confirm Webots shows that the robot has settled.

### Live joint overlay

1. Open **Motion Studio** and click a wrist marker on the live Webots image. Check that the **Joint Inspector** reads that wrist and the corresponding wrist slider opens. Select a knee marker and check that the leg group opens.
2. Orbit and zoom the camera, then preview an arm pose. Watch the markers follow the visible joints. Toggle **Joint markers** to hide and show them. Check that an out-of-view joint remains selectable through the joint inspector.


### Reviewed emotion clips in live conversation

1. In **Motion Studio**, save three visibly distinct clips. Complete **Preview in Webots** for each, then assign it to **Joy**, **Concern**, or **Relief**. Reload the page and check that all three assignments still appear.
2. Open **Live interaction** and use **C · Adaptive**. Send “I passed my exam!”, “I'm worried,” and “Actually, I'm relieved!” in that order. Check that the selected Webots clip changes for each turn. The last response should acknowledge the emotional correction.
3. Start a new session and record “I passed my exam!” with the Windows microphone. Review the transcript and send it. Use **Read reply** to check audible speech and when the Joy motion starts. Interrupt it with **Stop audio**, verify that Webots stops, then replay.
4. Send “Great, I failed my exam again” and check that the studio asks for clarification and uses its standard gesture. Use **New session** to repeat the exam prompt in A and B and run a named scenario in Experiment Studio to check the fixed comparison.
5. Check CSV and JSON for the same clip ID and expression on each custom Webots run. Choose **Remove Joy clip** in Motion Studio, then repeat the joyful turn in Condition C and verify the standard Joy gesture.
