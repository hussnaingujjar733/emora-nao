Synthetic English voice saying “I passed my exam.” No participant audio.

```sh
ffmpeg -f lavfi -i "flite=text='i passed my exam':voice=slt" -af apad=pad_dur=0.25 -c:a libopus exam.webm
ffmpeg -i exam.webm -ar 16000 -ac 1 -af apad=pad_dur=2 exam.wav
```

The WebM exercises direct upload. The Chromium fake microphone uses the WAV with extra trailing silence.

The benchmark's `hello.webm` and `distance.webm` use the same FFmpeg options with the labelled phrases in `english.json`.
