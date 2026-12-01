"""Compare offline recognizers on a manifest of labelled WAV or WebM files."""
import argparse
import json
import re
import shutil
from pathlib import Path
from statistics import median
from time import perf_counter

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
    row = list(range(len(hypothesis) + 1))
    for index, expected in enumerate(reference, 1):
        next_row = [index]
        for column, actual in enumerate(hypothesis, 1):
            next_row.append(min(row[column] + 1, next_row[-1] + 1,
                                row[column - 1] + (expected != actual)))
        row = next_row
    return row[-1]


def evaluate(engine, fixtures):
    rows = []
    for name, reference, pcm in fixtures:
        started = perf_counter()
        hypothesis = engine.transcribe(pcm)
        elapsed = (perf_counter() - started) * 1000
        reference_words = words(reference)
        rows.append({"fixture": name, "reference": reference, "hypothesis": hypothesis,
                     "edits": edit_distance(reference_words, words(hypothesis)),
                     "reference_words": len(reference_words), "processing_ms": round(elapsed, 2)})
    return {"wer": sum(row["edits"] for row in rows) / sum(row["reference_words"] for row in rows),
            "median_processing_ms": median(row["processing_ms"] for row in rows), "fixtures": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--whisper-model", type=Path, help="Local Faster-Whisper model directory")
    args = parser.parse_args()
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
    report = {"pocketsphinx": evaluate(PocketSphinx(), fixtures)}
    if args.whisper_model:
        try:
            if not (args.whisper_model / "model.bin").is_file():
                raise FileNotFoundError("Pass a locally available model directory")
            report["faster_whisper"] = evaluate(FasterWhisper(args.whisper_model), fixtures)
        except (ImportError, OSError, RuntimeError, ValueError) as error:
            report["faster_whisper_error"] = str(error)
            print(json.dumps(report, indent=2))
            return 1
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
