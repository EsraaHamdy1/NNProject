"""
live_stream.py — Real-time mic + webcam streaming with OpenAI Whisper API.

Architecture:
- streamlit-webrtc captures mic + webcam frames continuously
- Audio frames buffered and downmixed to 16 kHz mono
- A background worker thread sends each CHUNK_SECONDS of audio to OpenAI Whisper API
- Transcript chunks appear in shared state; UI polls and renders them
- On Stop: full waveform + chunk segments are returned for final synthesis
"""

import os
import io
import time
import wave
import threading
from collections import deque

import numpy as np


# ── Module-level shared state ────────────────────────────────────────────────

_AUDIO_BUFFER: deque = deque(maxlen=16_000 * 60 * 30)   # up to 30 min @ 16 kHz
_LIVE_SEGMENTS: list[dict] = []
_FULL_WAVEFORM: list[np.ndarray] = []
_LATEST_FRAME = {"image": None, "ts": None}

_STATE = {
    "recording":    False,
    "started_at":   None,
    "stop_event":   None,
    "worker":       None,
    "api_key":      None,
    "language":     None,
    "error":        None,
}

_LOCK = threading.Lock()

CHUNK_SECONDS = 5         # Send 5-second chunks to Whisper API
TARGET_SR     = 16_000


# ── WebRTC frame callbacks ───────────────────────────────────────────────────

def audio_frame_callback(frame):
    """Mic audio → mono float32 16 kHz → buffer."""
    try:
        arr = frame.to_ndarray()
        if arr.ndim == 2 and arr.shape[0] > 1:
            arr = arr.mean(axis=0)
        else:
            arr = arr.flatten()

        if arr.dtype == np.int16:
            arr = arr.astype(np.float32) / 32768.0
        elif arr.dtype == np.int32:
            arr = arr.astype(np.float32) / 2147483648.0
        else:
            arr = arr.astype(np.float32)

        sr = frame.sample_rate
        if sr != TARGET_SR:
            ratio = TARGET_SR / sr
            new_len = max(1, int(len(arr) * ratio))
            xp = np.linspace(0, len(arr) - 1, new_len)
            arr = np.interp(xp, np.arange(len(arr)), arr).astype(np.float32)

        with _LOCK:
            if _STATE["recording"]:
                _FULL_WAVEFORM.append(arr.copy())
                _AUDIO_BUFFER.extend(arr.tolist())
    except Exception as e:
        print(f"[live_stream] audio cb error: {e}")
    return frame


def video_frame_callback(frame):
    """Keep latest webcam frame for snapshots."""
    try:
        from PIL import Image
        arr = frame.to_ndarray(format="rgb24")
        with _LOCK:
            _LATEST_FRAME["image"] = Image.fromarray(arr)
            _LATEST_FRAME["ts"] = time.time()
    except Exception as e:
        print(f"[live_stream] video cb error: {e}")
    return frame


# ── Audio chunk → WAV bytes ──────────────────────────────────────────────────

def _samples_to_wav_bytes(samples: np.ndarray) -> bytes:
    """Convert float32 samples to 16-bit PCM WAV bytes (in-memory)."""
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype(np.int16)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TARGET_SR)
        w.writeframes(pcm.tobytes())
    return buf.getvalue()


# ── Background transcription worker ──────────────────────────────────────────

def _worker(stop_event: threading.Event):
    """Pull chunks from buffer → OpenAI Whisper API → append to live segments."""
    from openai import OpenAI
    client = OpenAI(api_key=_STATE["api_key"])

    chunk_samples = CHUNK_SECONDS * TARGET_SR
    elapsed = 0.0

    print("[live_stream] worker started")

    while not stop_event.is_set():
        with _LOCK:
            buf_size = len(_AUDIO_BUFFER)

        if buf_size >= chunk_samples:
            with _LOCK:
                samples = [_AUDIO_BUFFER.popleft() for _ in range(chunk_samples)]
            chunk = np.array(samples, dtype=np.float32)

            # Skip near-silence to save API calls
            rms = float(np.sqrt(np.mean(chunk ** 2)))
            if rms < 0.005:
                elapsed += CHUNK_SECONDS
                continue

            try:
                wav_bytes = _samples_to_wav_bytes(chunk)
                audio_io = io.BytesIO(wav_bytes)
                audio_io.name = "chunk.wav"

                kwargs = {
                    "model":           "whisper-1",
                    "file":            audio_io,
                    "response_format": "text",
                }
                if _STATE["language"] and _STATE["language"] != "Auto-detect":
                    lang_codes = {"English": "en", "Arabic": "ar", "French": "fr",
                                  "Spanish": "es", "German": "de"}
                    kwargs["language"] = lang_codes.get(
                        _STATE["language"], _STATE["language"].lower()[:2]
                    )

                text = client.audio.transcriptions.create(**kwargs)
                text = text.strip() if isinstance(text, str) else str(text).strip()

                if text:
                    with _LOCK:
                        _LIVE_SEGMENTS.append({
                            "start": elapsed,
                            "end":   elapsed + CHUNK_SECONDS,
                            "text":  text,
                        })
                    print(f"[live_stream] [{elapsed:.0f}s] {text[:80]}...")
            except Exception as e:
                print(f"[live_stream] API error: {e}")
                with _LOCK:
                    _STATE["error"] = str(e)

            elapsed += CHUNK_SECONDS
        else:
            time.sleep(0.3)

    print("[live_stream] worker stopped")


# ── Public API ────────────────────────────────────────────────────────────────

def start_recording(api_key: str, language: str | None = None):
    """Start recording and the background transcription worker."""
    with _LOCK:
        if _STATE["recording"]:
            return
        _AUDIO_BUFFER.clear()
        _LIVE_SEGMENTS.clear()
        _FULL_WAVEFORM.clear()
        _STATE["recording"]  = True
        _STATE["started_at"] = time.time()
        _STATE["api_key"]    = api_key
        _STATE["language"]   = language
        _STATE["error"]      = None

    stop_event = threading.Event()
    t = threading.Thread(target=_worker, args=(stop_event,), daemon=True)
    t.start()
    _STATE["stop_event"] = stop_event
    _STATE["worker"]     = t


def stop_recording() -> dict:
    """Stop recording. Wait briefly for any in-flight chunk to finish, then return data."""
    with _LOCK:
        if not _STATE["recording"]:
            return {"waveform": np.array([], dtype=np.float32),
                    "duration": 0.0, "segments": [], "frame": None, "error": None}
        _STATE["recording"] = False

    if _STATE["stop_event"]:
        _STATE["stop_event"].set()
    if _STATE["worker"]:
        _STATE["worker"].join(timeout=10.0)   # allow last chunk to finish

    # Flush any remaining buffered audio (less than CHUNK_SECONDS) by sending
    # one final chunk to the API
    with _LOCK:
        leftover = list(_AUDIO_BUFFER)
        _AUDIO_BUFFER.clear()
        elapsed = (len(_FULL_WAVEFORM) and sum(len(a) for a in _FULL_WAVEFORM) / TARGET_SR) - len(leftover) / TARGET_SR

    if leftover and len(leftover) > TARGET_SR:   # at least 1 second
        try:
            from openai import OpenAI
            client = OpenAI(api_key=_STATE["api_key"])
            chunk = np.array(leftover, dtype=np.float32)
            wav_bytes = _samples_to_wav_bytes(chunk)
            audio_io = io.BytesIO(wav_bytes)
            audio_io.name = "final.wav"
            kwargs = {"model": "whisper-1", "file": audio_io, "response_format": "text"}
            if _STATE["language"] and _STATE["language"] != "Auto-detect":
                lang_codes = {"English": "en", "Arabic": "ar", "French": "fr",
                              "Spanish": "es", "German": "de"}
                kwargs["language"] = lang_codes.get(
                    _STATE["language"], _STATE["language"].lower()[:2]
                )
            text = client.audio.transcriptions.create(**kwargs)
            text = text.strip() if isinstance(text, str) else str(text).strip()
            if text:
                with _LOCK:
                    _LIVE_SEGMENTS.append({
                        "start": max(0, elapsed),
                        "end":   max(0, elapsed) + len(leftover) / TARGET_SR,
                        "text":  text,
                    })
        except Exception as e:
            print(f"[live_stream] final chunk error: {e}")

    with _LOCK:
        full = (np.concatenate(_FULL_WAVEFORM) if _FULL_WAVEFORM
                else np.array([], dtype=np.float32))
        segments = list(_LIVE_SEGMENTS)
        frame    = _LATEST_FRAME["image"]
        error    = _STATE["error"]

    duration = len(full) / TARGET_SR
    return {"waveform": full, "duration": duration,
            "segments": segments, "frame": frame, "error": error}


def get_live_segments() -> list[dict]:
    with _LOCK:
        return list(_LIVE_SEGMENTS)


def get_latest_frame():
    with _LOCK:
        return _LATEST_FRAME["image"]


def is_recording() -> bool:
    return _STATE["recording"]


def get_elapsed_seconds() -> float:
    if not _STATE["started_at"]:
        return 0.0
    return time.time() - _STATE["started_at"]


def get_error() -> str | None:
    with _LOCK:
        return _STATE["error"]