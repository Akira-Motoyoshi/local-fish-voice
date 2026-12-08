"""Private, local-only voice cloning UI backed by MLX Fish S2 Pro."""

from __future__ import annotations

import io
import re
import tempfile
import threading
import uuid
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field

app = FastAPI(title="Local Fish Voice")
_work = tempfile.TemporaryDirectory(prefix="local-fish-voice-")
_voices: dict[str, Path] = {}
_models: dict[str, object] = {}
_lock = threading.Lock()


def _model(kind: str):
    with _lock:
        if kind not in _models:
            import mlx_speech

            _models[kind] = (
                mlx_speech.asr.load("qwen3-asr-1.7b")
                if kind == "asr"
                else mlx_speech.tts.load("fish-s2-pro")
            )
        return _models[kind]


def _decode_audio(data: bytes) -> tuple[np.ndarray, int]:
    """Decode WAV/FLAC/MP3 etc. with libsndfile; fall back to FFmpeg (PyAV) for m4a/AAC/MP4."""
    try:
        return sf.read(io.BytesIO(data), dtype="float32")
    except Exception:
        pass
    import av

    with av.open(io.BytesIO(data)) as container:
        stream = next((s for s in container.streams if s.type == "audio"), None)
        if stream is None:
            raise ValueError("no audio stream")
        sample_rate = stream.rate or stream.codec_context.sample_rate
        resampler = av.AudioResampler(format="flt", layout="mono", rate=sample_rate)
        parts = []
        for frame in container.decode(stream):
            for out in resampler.resample(frame):
                parts.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):
            parts.append(out.to_ndarray().reshape(-1))
    if not parts:
        raise ValueError("empty audio")
    return np.concatenate(parts).astype("float32"), int(sample_rate)


def _split_text(text: str, limit: int = 170) -> list[str]:
    """Keep each inference call short while accepting scripts of arbitrary length."""
    pieces = re.split(r"(?<=[。！？.!?\n])", text.strip())
    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if not piece:
            continue
        if len(current) + len(piece) > limit and current:
            chunks.append(current.strip())
            current = ""
        while len(piece) > limit:
            chunks.append(piece[:limit].strip())
            piece = piece[limit:]
        current += piece
    if current.strip():
        chunks.append(current.strip())
    return [chunk for chunk in chunks if chunk]


@app.get("/", response_class=HTMLResponse)
def home():
    return Path(__file__).with_name("index.html").read_text(encoding="utf-8")


@app.post("/api/analyze")
def analyze(audio: UploadFile = File(...)):
    data = audio.file.read(25 * 1024 * 1024 + 1)
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(413, "音声ファイルは25 MB以下にしてください。")
    try:
        samples, sample_rate = _decode_audio(data)
    except Exception as exc:
        raise HTTPException(400, "音声を読み込めません。WAV、MP3、FLAC、M4Aなどを試してください。") from exc
    if samples.ndim == 2:
        samples = samples.mean(axis=1)
    duration = len(samples) / sample_rate
    if duration < 3 or duration > 30:
        raise HTTPException(400, "参照音声は3〜30秒にしてください。")
    voice_id = uuid.uuid4().hex
    path = Path(_work.name) / f"{voice_id}.wav"
    sf.write(path, samples, sample_rate)
    try:
        result = _model("asr").generate(str(path))
    except Exception as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(500, f"ローカル文字起こしに失敗しました: {exc}") from exc
    _voices[voice_id] = path
    return {"voice_id": voice_id, "transcript": result.text.strip(), "duration": round(duration, 1)}


class GenerateRequest(BaseModel):
    voice_id: str
    reference_text: str = Field(min_length=1)
    text: str = Field(min_length=1)


@app.post("/api/generate")
def generate(request: GenerateRequest):
    path = _voices.get(request.voice_id)
    if path is None or not path.exists():
        raise HTTPException(404, "参照音声がありません。再度読み込んでください。")
    chunks = _split_text(request.text)
    if not chunks:
        raise HTTPException(400, "読み上げる文章を入力してください。")
    try:
        model = _model("tts")
        reference = model.prepare_reference(str(path), reference_text=request.reference_text.strip())
        waveforms = []
        sample_rate = None
        for chunk in chunks:
            result = model.generate(chunk, reference_audio=reference, max_new_tokens=1024)
            sample_rate = result.sample_rate
            waveforms.append(np.asarray(result.waveform).reshape(-1))
            waveforms.append(np.zeros(int(sample_rate * 0.18), dtype="float32"))
        combined = np.concatenate(waveforms[:-1])
        output = io.BytesIO()
        sf.write(output, combined, sample_rate, format="WAV")
        return Response(output.getvalue(), media_type="audio/wav", headers={"Content-Disposition": 'attachment; filename="speech.wav"'})
    except Exception as exc:
        raise HTTPException(500, f"ローカル音声生成に失敗しました: {exc}") from exc


@app.get("/api/health")
def health():
    return {"status": "ok", "models_loaded": list(_models)}
