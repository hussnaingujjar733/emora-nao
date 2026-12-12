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
