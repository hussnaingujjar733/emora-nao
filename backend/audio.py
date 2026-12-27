import asyncio
import logging
import math
import os
import shutil
import subprocess
from array import array
from pathlib import Path
from time import perf_counter
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from pocketsphinx import Decoder
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

MAX_BYTES = 2 * 1024 * 1024
MAX_SECONDS = 20
logger = logging.getLogger(__name__)
SAMPLE_RATE = 16000
FORMATS = {"audio/webm": "matroska", "audio/ogg": "ogg", "audio/mp4": "mov", "audio/wav": "wav"}


class InvalidAudio(ValueError):
    pass


class Transcriber(Protocol):
    def transcribe(self, pcm: bytes) -> str: ...


class PocketSphinx:
    name = "PocketSphinx"

    def transcribe(self, pcm: bytes) -> str:
        decoder = Decoder(loglevel="ERROR")
        decoder.start_utt()
        decoder.process_raw(pcm, no_search=False, full_utt=True)
        decoder.end_utt()
        hypothesis = decoder.hyp()
        return hypothesis.hypstr.strip() if hypothesis else ""


class FasterWhisper:
    name = "Faster-Whisper"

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

class Transcript(BaseModel):
    text: str
    audio_ms: int
    transcription_ms: float
    recognizer: str
    voice_energy: float


def decode_audio(data: bytes, demuxer: str, ffmpeg: str) -> bytes:
    try:
        result = subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "pipe",
             "-threads", "1", "-f", demuxer, "-i", "pipe:0", "-map", "0:a:0",
             "-t", str(MAX_SECONDS + 1), "-ac", "1", "-ar", str(SAMPLE_RATE),
             "-f", "s16le", "pipe:1"],
            input=data, capture_output=True, timeout=5, check=False,
        )
    except subprocess.TimeoutExpired:
        raise InvalidAudio("Audio conversion timed out.") from None
    samples = array("h")
    if result.returncode or not result.stdout:
        raise InvalidAudio("Could not decode the recording.")
    if len(result.stdout) > 2 * SAMPLE_RATE * MAX_SECONDS:
        raise InvalidAudio("Recording exceeds 20 seconds.")
    samples.frombytes(result.stdout)
    if len(samples) < SAMPLE_RATE // 5 or max(map(abs, samples)) < 100:
        raise InvalidAudio("No speech detected. Try recording again.")
    return result.stdout


def configured_recognizer(baseline: PocketSphinx) -> Transcriber:
    location = os.getenv("EMORA_WHISPER_MODEL_DIR")
    if location:
        try:
            path = Path(location).expanduser().resolve()
            if not (path / "model.bin").is_file():
                raise FileNotFoundError("Set EMORA_WHISPER_MODEL_DIR to a local model snapshot.")
            return FasterWhisper(path)
        except (ImportError, OSError, RuntimeError, ValueError) as failure:
            logger.warning("Faster-Whisper could not start (%s). Using PocketSphinx.", type(failure).__name__)
    return baseline


def audio_router(transcriber: Transcriber | None = None) -> APIRouter:
    router = APIRouter()
    baseline = PocketSphinx()
    engine = transcriber if transcriber is not None else configured_recognizer(baseline)
    ffmpeg = shutil.which("ffmpeg")
    slot = asyncio.Lock()

    def transcription_error(status: int, reason: str) -> HTTPException:
        logger.warning("Transcription rejected (%d): %s", status, reason)
        return HTTPException(status, reason)

    @router.post("/api/transcriptions", response_model=Transcript)
    async def transcribe(request: Request):
        if ffmpeg is None:
            raise transcription_error(503, "Transcription requires FFmpeg.")
        mime = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if mime not in FORMATS:
            raise transcription_error(415, "Unsupported recording format.")
        data = bytearray()
        try:
            async with asyncio.timeout(10):
                async for chunk in request.stream():
                    if len(data) + len(chunk) > MAX_BYTES:
                        raise transcription_error(413, "Recording exceeds 2 MiB.")
                    data.extend(chunk)
        except TimeoutError:
            raise transcription_error(408, "Recording upload timed out.") from None
        if not data:
            raise transcription_error(422, "Recording is empty.")
        if slot.locked():
            raise transcription_error(503, "Transcription is busy. Try again.")
        started = perf_counter()
        try:
            async with slot:
                pcm = await run_in_threadpool(decode_audio, bytes(data), FORMATS[mime], ffmpeg)
                used = engine
                try:
                    text = await run_in_threadpool(engine.transcribe, pcm)
                except (OSError, RuntimeError):
                    if transcriber is not None or engine is baseline:
                        raise
                    logger.warning("Faster-Whisper failed for this request. Using PocketSphinx.")
                    used = baseline
                    text = await run_in_threadpool(baseline.transcribe, pcm)
        except InvalidAudio as failure:
            raise transcription_error(422, str(failure)) from None
        except (OSError, RuntimeError):
            raise transcription_error(503, "Speech recognition is unavailable.") from None
        text = text.strip()
        if not text:
            raise transcription_error(422, "No speech recognized. Try recording again.")
        samples = array("h")
        samples.frombytes(pcm)
        voice_energy = math.sqrt(sum(sample * sample for sample in samples) / len(samples)) / 32768
        return Transcript(text=text, audio_ms=len(pcm) * 1000 // (2 * SAMPLE_RATE),
                          transcription_ms=round((perf_counter() - started) * 1000, 1),
                          recognizer=getattr(used, "name", "Local recognizer"),
                          voice_energy=round(voice_energy, 4))

    return router
