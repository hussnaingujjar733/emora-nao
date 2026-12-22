"""Record native Webots gesture previews for the silent evaluation rehearsal."""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from uuid import NAMESPACE_URL, uuid5


def request(origin, path, *, method="GET", body=None):
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(origin + "/api/simulator" + path, data=data, method=method,
                         headers={"Content-Type": "application/json"}), timeout=5) as response:
        return response.read()


CAMERAS = {"front": {"yaw": 0, "pitch": 10, "zoom": 1},
           "three-quarter": {"yaw": 50, "pitch": 10, "zoom": 1}}
GESTURES = {"joy": "JOY_01", "concern": "CONCERN_01"}
# Each curve translates output video time to time in the same recorded motion.
# This changes cadence and onset without changing the source motion or clip length.
TIMING = {
    "original": [(0, 0), (1, 1)],
    "late": [(0, 0), (0.18, 0), (0.9, 0.9), (1, 1)],
    "early": [(0, 0), (0.35, 0.53), (0.83, 0.92), (1, 1)],
    "hold": [(0, 0), (0.27, 0.43), (0.63, 0.57), (1, 1)],
}


def capture(origin, gesture):
    frames = []
    job = None
    started = time.monotonic()
    for index in range(48):
        time.sleep(max(0, started + index / 12 - time.monotonic()))
        if index == 4:
            job = json.loads(request(origin, "/previews", method="POST", body={"gesture_id": gesture}))["id"]
        frames.append(request(origin, "/frame.jpg"))
    state = json.loads(request(origin, f"/previews/{job}"))["state"]
    if state != "completed" or len(set(frames)) < 8:
        raise RuntimeError(f"Unusable recording for {gesture}. Final Webots state was {state}.")
    return frames


def encode(frames, output, curve):
    samples = []
    last = len(frames) - 1
    for index in range(len(frames)):
        time_ratio = index / last
        for (start, source_start), (end, source_end) in zip(curve, curve[1:]):
            if time_ratio <= end:
                source = source_start + (source_end - source_start) * (time_ratio - start) / (end - start)
                samples.append(frames[round(last * source)])
                break
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-f", "image2pipe",
                    "-framerate", "12", "-c:v", "mjpeg", "-i", "pipe:0", "-an",
                    "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-b:v", "0", "-crf", "37",
                    "-deadline", "good", "-cpu-used", "4", "-threads", "2", str(output)],
                   input=b"".join(samples), check=True)
    return hashlib.sha256(output.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:7860")
    parser.add_argument("--output", type=Path, required=True, help="New directory for WebM assets and manifest.")
    args = parser.parse_args()
    parsed = urlparse(args.url)
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1", "localhost"}
            or parsed.username or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
        parser.error("Use a private localhost Studio origin.")
    origin = args.url.rstrip("/")
    status = json.loads(request(origin, "/status"))
    if not (status["camera_controls"] and status["connected"] and status["motion_profile"] == "expressive-v2"):
        raise SystemExit("Start the expressive Webots controller and camera first.")
    args.output.mkdir()
    manifest = {
        "version": "gesture-repair-rehearsal-v1", "purpose": "rehearsal",
        "basis": "Illustrative repair choices using timing variants of approved Webots R2025a recordings.",
        "choices": ["joy", "concern", "surprise", "neutral", "unclear"], "clips": {}, "trials": [],
    }
    original = json.loads(request(origin, "/camera"))
    try:
        for view, camera in CAMERAS.items():
            request(origin, "/camera", method="PUT", body={"view": camera})
            time.sleep(0.9)
            for emotion, gesture in GESTURES.items():
                frames = capture(origin, gesture)
                items = []
                for variant, curve in TIMING.items():
                    clip = str(uuid5(NAMESPACE_URL, f"emora-nao/gesture-repair-rehearsal-v1/{view}/{emotion}/{variant}"))
                    checksum = encode(frames, args.output / f"{clip}.webm", curve)
                    items.append(clip)
                    manifest["clips"][clip] = {"expression": emotion, "view": view, "sha256": checksum,
                                               "source": f"{gesture} / {variant}"}
                fixed, alternate = items[2:]
                other_label = "concern" if emotion == "joy" else "joy"
                for first, contrast in ((items[0], items[1]), (items[1], items[0])):
                    repairs = {"neutral": alternate, other_label: contrast}
                    manifest["trials"].append({"first": first, "fixed": fixed, "repairs": repairs})
                print(view, gesture, "completed", flush=True)
    finally:
        request(origin, "/camera", method="PUT", body=original)
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
