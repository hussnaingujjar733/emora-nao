import asyncio
import shutil
import subprocess
from array import array
from time import perf_counter
from typing import Protocol

from fastapi import APIRouter, HTTPException, Request
from pocketsphinx import Decoder
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

MAX_BYTES = 2 * 1024 * 1024
MAX_SECONDS = 20
SAMPLE_RATE = 16000
FORMATS = {"audio/webm": "matroska", "audio/ogg": "ogg", "audio/mp4": "mov", "audio/wav": "wav"}


class InvalidAudio(ValueError):
    pass


class Transcriber(Protocol):
    def transcribe(self, pcm: bytes) -> str: ...


class PocketSphinx:
    def transcribe(self, pcm: bytes) -> str:
        decoder = Decoder(loglevel="ERROR")
        decoder.start_utt()
        decoder.process_raw(pcm, no_search=False, full_utt=True)
        decoder.end_utt()
        hypothesis = decoder.hyp()
        return hypothesis.hypstr.strip() if hypothesis else ""


class Transcript(BaseModel):
    text: str
    audio_ms: int
    transcription_ms: float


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


def audio_router(transcriber: Transcriber | None = None) -> APIRouter:
    router = APIRouter()
    engine = transcriber if transcriber is not None else PocketSphinx()
    ffmpeg = shutil.which("ffmpeg")
    slot = asyncio.Lock()

    @router.post("/api/transcriptions", response_model=Transcript)
    async def transcribe(request: Request):
        if ffmpeg is None:
            raise HTTPException(503, "Transcription requires FFmpeg.")
        mime = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
        if mime not in FORMATS:
            raise HTTPException(415, "Unsupported recording format.")
        data = bytearray()
        try:
            async with asyncio.timeout(10):
                async for chunk in request.stream():
                    if len(data) + len(chunk) > MAX_BYTES:
                        raise HTTPException(413, "Recording exceeds 2 MiB.")
                    data.extend(chunk)
        except TimeoutError:
            raise HTTPException(408, "Recording upload timed out.") from None
        if not data:
            raise HTTPException(422, "Recording is empty.")
        if slot.locked():
            raise HTTPException(503, "Transcription is busy. Try again.")
        started = perf_counter()
        try:
            async with slot:
                pcm = await run_in_threadpool(decode_audio, bytes(data), FORMATS[mime], ffmpeg)
                text = await run_in_threadpool(engine.transcribe, pcm)
        except InvalidAudio as failure:
            raise HTTPException(422, str(failure)) from None
        except (OSError, RuntimeError):
            raise HTTPException(503, "Speech recognition is unavailable.") from None
        if not text:
            raise HTTPException(422, "No speech recognized. Try recording again.")
        return Transcript(text=text, audio_ms=len(pcm) * 1000 // (2 * SAMPLE_RATE),
                          transcription_ms=round((perf_counter() - started) * 1000, 1))

    return router
