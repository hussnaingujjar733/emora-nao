"""Mux one frozen NAO video and one speech recording at two controlled offsets."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path


def duration_ms(media):
    duration = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(media)],
        text=True,
    )
    return round(float(duration) * 1000)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--video", type=Path, required=True, help="Frozen, silent WebM gesture clip.")
    parser.add_argument("--speech", type=Path, required=True, help="Recorded or synthetic speech file.")
    parser.add_argument("--first-ms", type=int, required=True, help="Speech start offset from the first video frame.")
    parser.add_argument("--second-ms", type=int, required=True, help="Alternative speech start offset.")
    parser.add_argument("--output", type=Path, required=True, help="New directory for the two videos and manifest.")
    args = parser.parse_args()
    video_ms = duration_ms(args.video)
    speech_ms = duration_ms(args.speech)
    offsets = (args.first_ms, args.second_ms)
    if min(offsets) < 0 or offsets[0] == offsets[1] or max(offsets) + speech_ms > video_ms:
        parser.error("Use two distinct nonnegative offsets that fit the whole speech recording into the video.")
    args.output.mkdir()
    manifest = {"duration_ms": video_ms, "video_sha256": hashlib.sha256(args.video.read_bytes()).hexdigest(),
                "speech_sha256": hashlib.sha256(args.speech.read_bytes()).hexdigest(), "versions": []}
    for variant, offset in zip(("a", "b"), offsets):
        output = args.output / f"{variant}.webm"
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error",
                        "-i", str(args.video), "-i", str(args.speech), "-map", "0:v:0", "-map", "1:a:0",
                        "-map_metadata", "-1", "-c:v", "copy", "-c:a", "libopus", "-ac", "1",
                        "-af", f"adelay={offset}:all=1,apad", "-t", f"{video_ms / 1000:.3f}", str(output)], check=True)
        manifest["versions"].append({"id": variant, "speech_offset_ms": offset,
                                     "sha256": hashlib.sha256(output.read_bytes()).hexdigest()})
    (args.output / "timing.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
