"""Compare offline recognizers on a manifest of labelled WAV or WebM files."""
import argparse
import json
import platform
import re
import shutil
from pathlib import Path
from statistics import median
from time import perf_counter

from jiwer import process_words

from .audio import FORMATS, PocketSphinx, decode_audio


class FasterWhisper:
    def __init__(self, path: Path):
        import numpy as np
        from faster_whisper import WhisperModel

        self.numpy = np
        self.model = WhisperModel(str(path), device="cpu", compute_type="int8",
                                  local_files_only=True, cpu_threads=2)

    def transcribe(self, pcm: bytes) -> str:
        audio = self.numpy.frombuffer(pcm, dtype="<i2").astype("float32") / 32768
        segments, _ = self.model.transcribe(audio, language="en", beam_size=1,
                                            condition_on_previous_text=False)
        return " ".join(segment.text.strip() for segment in segments)


def words(text):
    return re.findall(r"[a-z0-9]+(?:'[a-z0-9]+)?", text.lower().replace("’", "'"))


def edit_distance(reference, hypothesis):
    if not reference:
        return len(hypothesis)
    scores = process_words(" ".join(reference), " ".join(hypothesis))
    return scores.substitutions + scores.deletions + scores.insertions


def evaluate(engine, fixtures, repetitions: int = 1):
    rows = []
    for name, reference, pcm in fixtures:
        elapsed = []
        hypothesis = ""
        for _ in range(repetitions):
            started = perf_counter()
            hypothesis = engine.transcribe(pcm)
            elapsed.append(round((perf_counter() - started) * 1000, 2))
        reference_words = words(reference)
        rows.append({"fixture": name, "reference": reference, "hypothesis": hypothesis,
                     "edits": edit_distance(reference_words, words(hypothesis)),
                     "reference_words": len(reference_words), "processing_ms": median(elapsed), "latency_samples_ms": elapsed})
    return {"wer": sum(row["edits"] for row in rows) / sum(row["reference_words"] for row in rows),
            "median_processing_ms": median(row["processing_ms"] for row in rows), "fixtures": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--whisper-model", type=Path, help="Local Faster-Whisper model directory")
    parser.add_argument("--repetitions", type=int, default=3, help="Timed runs per recording")
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions must be positive")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        parser.error("FFmpeg is required")
    fixtures = []
    for item in json.loads(args.manifest.read_text()):
        path = args.manifest.parent / item["file"]
        fixtures.append((item["file"], item["text"],
                         decode_audio(path.read_bytes(), FORMATS["audio/" + path.suffix[1:]], ffmpeg)))
    if not fixtures or any(not words(reference) for _, reference, _ in fixtures):
        parser.error("Provide at least one fixture with a nonempty reference")
    report = {"platform": platform.platform(), "repetitions": args.repetitions,
              "pocketsphinx": evaluate(PocketSphinx(), fixtures, args.repetitions)}
    if args.whisper_model:
        try:
            if not (args.whisper_model / "model.bin").is_file():
                raise FileNotFoundError("Pass a locally available model directory")
            report["faster_whisper"] = evaluate(FasterWhisper(args.whisper_model), fixtures, args.repetitions)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            report["faster_whisper_error"] = str(error)
            print(json.dumps(report, indent=2))
            return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
